"""Battle-trigger resolution window using the official 101.4 ordering.

This coordinates trigger identities and ordering only. Detection of which card
abilities trigger, and execution of each card's effect, remain external and
must be explicitly verified by the caller.
"""
from dataclasses import dataclass

from .effect_ordering import EffectClass, EffectQueue, PendingEffect
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 101.4a; 701.13b; 701.13d"


@dataclass(frozen=True)
class BattleTriggerWindow:
    queue: EffectQueue
    seen_trigger_ids: tuple[str, ...] = ()
    initial_detection_complete: bool = False

    @classmethod
    def create(cls, turn_player_id: str, non_turn_player_id: str):
        try:
            return cls(EffectQueue(turn_player_id, non_turn_player_id))
        except (AttributeError, TypeError, ValueError):
            raise ValueError("ターンプレイヤーと非ターンプレイヤーを正しく指定してください")

    def collect_initial(self, triggers: tuple, *, detection_complete: bool):
        if self.initial_detection_complete or self.queue.pending or self.queue.resolving_effect_id is not None:
            return _unknown("初回の誘発能力収集を開始できる状態ではありません"), self
        if detection_complete is not True:
            return _unknown("バトル結果による誘発能力を完全に検出できていません"), self
        return self._append(triggers, mark_initial=True)

    def _validate_new(self, triggers: tuple):
        if not isinstance(triggers, tuple):
            return "誘発能力一覧はtupleで指定してください"
        ids = []
        allowed_controllers = {
            self.queue.turn_player_id, self.queue.non_turn_player_id,
        }
        for trigger in triggers:
            if not isinstance(trigger, PendingEffect):
                return "誘発能力データの形式が不正です"
            if not isinstance(trigger.effect_id, str) or not trigger.effect_id.strip():
                return "誘発能力IDが空または不正です"
            if (not isinstance(trigger.controller_id, str)
                    or not trigger.controller_id.strip()
                    or trigger.controller_id not in allowed_controllers):
                return "誘発能力のコントローラーを特定できません"
            # Battle-result and after-battle triggers are ordinary effects.
            # Shield-declaration classes do not belong in this 701.13 window.
            if trigger.effect_class is not EffectClass.OTHER:
                return "バトル誘発能力に不適切な効果分類が指定されています"
            ids.append(trigger.effect_id)
        if len(ids) != len(set(ids)):
            return "同じ収集内で誘発能力IDが重複しています"
        if set(ids).intersection(self.seen_trigger_ids):
            return "処理済みまたは待機中の誘発能力IDが再利用されています"
        return None

    def _append(self, triggers: tuple, *, mark_initial: bool = False):
        error = self._validate_new(triggers)
        if error:
            return _unknown(error), self
        queue = self.queue
        for trigger in triggers:
            decision, queue = queue.add(
                trigger.effect_id, trigger.controller_id, trigger.effect_class,
            )
            if decision.status is not DecisionStatus.LEGAL:
                return decision, self
        updated = BattleTriggerWindow(
            queue,
            self.seen_trigger_ids + tuple(x.trigger_id for x in triggers),
            self.initial_detection_complete or mark_initial,
        )
        return RuleDecision(DecisionStatus.LEGAL, "バトル誘発能力を待機列に登録しました", SOURCE), updated

    def next_candidates(self):
        if not self.initial_detection_complete:
            return _unknown("初回の誘発能力検出が完了していません"), None
        return self.queue.next_effect()

    def declare(self, trigger_id: str):
        if not self.initial_detection_complete:
            return _unknown("初回の誘発能力検出が完了していません"), self
        decision, queue = self.queue.declare(trigger_id)
        if decision.status is not DecisionStatus.LEGAL:
            return decision, self
        return decision, BattleTriggerWindow(
            queue, self.seen_trigger_ids, self.initial_detection_complete,
        )

    def finish(
        self,
        trigger_id: str,
        *,
        resolution_confirmed: bool,
        newly_triggered: tuple = (),
        new_trigger_detection_complete: bool,
    ):
        if not self.initial_detection_complete:
            return _unknown("初回の誘発能力検出が完了していません"), self
        if new_trigger_detection_complete is not True:
            return _unknown("現在の効果によって新たに誘発した能力の検出が完了していません"), self
        if self.queue.resolving_effect_id != trigger_id:
            return _unknown("解決中の誘発能力IDと一致しません"), self
        error = self._validate_new(newly_triggered)
        if error:
            return _unknown(error), self
        decision, queue = self.queue.finish(
            trigger_id, resolution_confirmed=resolution_confirmed,
        )
        if decision.status is not DecisionStatus.LEGAL:
            return decision, self
        updated = BattleTriggerWindow(
            queue, self.seen_trigger_ids, self.initial_detection_complete,
        )
        return updated._append(newly_triggered)

    def complete(self):
        if not self.initial_detection_complete:
            return _unknown("初回の誘発能力検出が完了していません")
        if self.queue.resolving_effect_id is not None or self.queue.pending:
            return _unknown("未解決のバトル誘発能力が残っています")
        return RuleDecision(DecisionStatus.LEGAL, "このバトル誘発能力群は全て解決済みです", SOURCE)


def _unknown(reason: str) -> RuleDecision:
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)

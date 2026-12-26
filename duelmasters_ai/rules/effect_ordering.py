"""Simultaneous effect ordering for Comprehensive Game Rules Ver.1.55, 101.4.

This is a queue policy only. It does not discover, interpret, or execute effects.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 101.4-101.4g"


class EffectClass(str, Enum):
    S_TRIGGER = "s_trigger"
    S_BACK = "s_back"
    G_STRIKE = "g_strike"
    SABAKI_Z = "sabaki_z"
    OTHER = "other"


SPECIAL_CLASSES = {
    EffectClass.S_TRIGGER, EffectClass.S_BACK,
    EffectClass.G_STRIKE, EffectClass.SABAKI_Z,
}


class QueueStatus(str, Enum):
    READY = "ready"
    RESOLVING = "resolving"


@dataclass(frozen=True)
class PendingEffect:
    effect_id: str
    controller_id: str
    effect_class: EffectClass
    arrival_order: int


@dataclass(frozen=True)
class EffectQueue:
    turn_player_id: str
    non_turn_player_id: str
    pending: tuple[PendingEffect, ...] = ()
    resolving_effect_id: str | None = None
    next_arrival_order: int = 0
    resolving_effect_class: EffectClass | None = None
    priority_arrival_order: int | None = None

    def __post_init__(self):
        if not self.turn_player_id.strip() or not self.non_turn_player_id.strip():
            raise ValueError("プレイヤーIDは空にできません")
        if self.turn_player_id == self.non_turn_player_id:
            raise ValueError("ターンプレイヤーと非ターンプレイヤーは異なる必要があります")
        ids = [x.effect_id for x in self.pending]
        if len(ids) != len(set(ids)):
            raise ValueError("effect_id は重複できません")

    def add(self, effect_id: str, controller_id: str, effect_class: EffectClass, *, triggered_during_special_resolution: bool = False):
        decision, updated = self.add_batch(
            ((effect_id, controller_id, effect_class),),
            triggered_during_special_resolution=triggered_during_special_resolution,
        )
        return decision, updated

    def add_batch(
        self,
        effects: tuple[tuple[str, str, EffectClass], ...],
        *,
        triggered_during_special_resolution: bool = False,
    ):
        """Register effects detected in one simultaneous event as one batch.

        Shared arrival_order is essential: 101.4a can offer all simultaneous
        turn-player shield abilities before the non-turn player's, while
        101.4g can move the entire newly waiting batch ahead of older batches.
        """
        if not isinstance(effects, tuple):
            return RuleDecision(DecisionStatus.UNKNOWN, "効果バッチの形式を確認できません", SOURCE), self
        if type(triggered_during_special_resolution) is not bool:
            return RuleDecision(DecisionStatus.UNKNOWN, "101.4gの発生タイミング確認値が不正です", SOURCE), self
        if triggered_during_special_resolution and (
            self.resolving_effect_id is None
            or self.resolving_effect_class not in SPECIAL_CLASSES
        ):
            return RuleDecision(DecisionStatus.UNKNOWN, "101.4gはS・トリガー等の解決中に限られます", SOURCE), self
        if not effects:
            return RuleDecision(DecisionStatus.LEGAL, "追加する待機効果はありません", SOURCE), self
        existing_ids = {item.effect_id for item in self.pending}
        if self.resolving_effect_id is not None:
            existing_ids.add(self.resolving_effect_id)
        incoming_ids = []
        for item in effects:
            if not isinstance(item, tuple) or len(item) != 3:
                return RuleDecision(DecisionStatus.UNKNOWN, "効果バッチの要素形式が不正です", SOURCE), self
            effect_id, controller_id, effect_class = item
            if not isinstance(effect_id, str) or not effect_id.strip():
                return RuleDecision(DecisionStatus.UNKNOWN, "効果IDを特定できません", SOURCE), self
            if controller_id not in (self.turn_player_id, self.non_turn_player_id):
                return RuleDecision(DecisionStatus.UNKNOWN, "効果のコントローラーを特定できません", SOURCE), self
            if not isinstance(effect_class, EffectClass):
                return RuleDecision(DecisionStatus.UNKNOWN, "効果分類を確認できません", SOURCE), self
            if triggered_during_special_resolution and effect_class not in SPECIAL_CLASSES:
                return RuleDecision(DecisionStatus.UNKNOWN, "101.4gで優先される新規効果はS・トリガー等に限られます", SOURCE), self
            incoming_ids.append(effect_id)
        if len(set(incoming_ids)) != len(incoming_ids) or existing_ids.intersection(incoming_ids):
            return RuleDecision(DecisionStatus.UNKNOWN, "効果IDが重複しています", SOURCE), self

        arrival_order = self.next_arrival_order
        additions = tuple(
            PendingEffect(effect_id, controller_id, effect_class, arrival_order)
            for effect_id, controller_id, effect_class in effects
        )
        return (
            RuleDecision(DecisionStatus.LEGAL, "同時に待機した効果を1つのバッチとして登録しました", SOURCE),
            EffectQueue(
                self.turn_player_id,
                self.non_turn_player_id,
                self.pending + additions,
                self.resolving_effect_id,
                arrival_order + 1,
                self.resolving_effect_class,
                arrival_order if triggered_during_special_resolution else self.priority_arrival_order,
            ),
        )

    def next_effect(self):
        if self.resolving_effect_id is not None:
            return RuleDecision(DecisionStatus.UNKNOWN, "現在の効果の解決完了を先に記録してください", SOURCE), None, self
        if not self.pending:
            return RuleDecision(DecisionStatus.LEGAL, "待機効果はありません", SOURCE), None, self

        special = [x for x in self.pending if x.effect_class in SPECIAL_CLASSES]
        if special:
            # 101.4a: special shield abilities resolve turn player first.
            # 101.4g: newly waiting special abilities preempt older waiting ones.
            eligible_orders = {x.arrival_order for x in special}
            selected_order = (
                self.priority_arrival_order
                if self.priority_arrival_order in eligible_orders
                else min(eligible_orders)
            )
            newest_batch = [x for x in special if x.arrival_order == selected_order]
            active = [x for x in newest_batch if x.controller_id == self.turn_player_id]
            candidates = active or [x for x in newest_batch if x.controller_id == self.non_turn_player_id]
        else:
            active = [x for x in self.pending if x.controller_id == self.turn_player_id]
            candidates = active or [x for x in self.pending if x.controller_id == self.non_turn_player_id]

        # The controller chooses among their eligible effects; the engine
        # returns the candidate IDs and never invents the player's choice.
        ids = tuple(x.effect_id for x in candidates)
        return RuleDecision(DecisionStatus.LEGAL, "次に解決可能な効果候補を提示します", SOURCE), ids, self

    def declare(self, effect_id: str):
        decision, candidates, _ = self.next_effect()
        if decision.status is not DecisionStatus.LEGAL or candidates is None or effect_id not in candidates:
            return RuleDecision(DecisionStatus.ILLEGAL if candidates is not None else DecisionStatus.UNKNOWN,
                                "現在のルール順で宣言できない効果です", SOURCE), self
        return RuleDecision(DecisionStatus.LEGAL, "効果の解決を開始しました", SOURCE), EffectQueue(
            self.turn_player_id, self.non_turn_player_id, self.pending,
            effect_id, self.next_arrival_order,
            next(x.effect_class for x in self.pending if x.effect_id == effect_id),
            self.priority_arrival_order)

    def finish(self, effect_id: str, *, resolution_confirmed: bool):
        if self.resolving_effect_id != effect_id:
            return RuleDecision(DecisionStatus.UNKNOWN, "解決中の効果IDと一致しません", SOURCE), self
        if not resolution_confirmed:
            return RuleDecision(DecisionStatus.UNKNOWN, "効果の解決完了が確認できません", SOURCE), self
        remaining = tuple(x for x in self.pending if x.effect_id != effect_id)
        return RuleDecision(DecisionStatus.LEGAL, "効果の解決完了を記録しました", SOURCE), EffectQueue(
            self.turn_player_id, self.non_turn_player_id, remaining,
            None, self.next_arrival_order, None, self.priority_arrival_order)

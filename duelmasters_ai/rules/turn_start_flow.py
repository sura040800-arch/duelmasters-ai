"""Turn-start ordering coordinator (official rules 500.4, 501.1-501.2a).

This coordinator tracks ordering gates only. It does not detect card abilities,
apply effects, or decide card-specific legality. Unknown facts must stop flow.
"""
from dataclasses import dataclass
from enum import Enum

from duelmasters_ai.rules import DecisionStatus, RuleDecision
from duelmasters_ai.rules.turn_start import TurnStartUntapResult

_SOURCE = "総合ゲームルール Ver.1.55 500.4, 501.1-501.2a"


class TurnStartPhase(str, Enum):
    UNTAP_SELECTION = "untap_selection"
    SILENT_SKILL_RESOLUTION = "silent_skill_resolution"
    TURN_START_TRIGGER_COLLECTION = "turn_start_trigger_collection"
    TURN_START_TRIGGER_RESOLUTION = "turn_start_trigger_resolution"
    COMPLETE = "complete"


@dataclass(frozen=True)
class TurnStartFlow:
    phase: TurnStartPhase = TurnStartPhase.UNTAP_SELECTION
    silent_skill_pending: tuple[str, ...] = ()
    turn_start_triggers_pending: int | None = None
    turn_start_triggers_resolved: int = 0

    def _valid_state(self) -> bool:
        if not isinstance(self.phase, TurnStartPhase):
            return False
        if not isinstance(self.silent_skill_pending, tuple):
            return False
        if any(not isinstance(item, str) or not item.strip() for item in self.silent_skill_pending):
            return False
        if len(self.silent_skill_pending) != len(set(self.silent_skill_pending)):
            return False
        pending = self.turn_start_triggers_pending
        resolved = self.turn_start_triggers_resolved
        if pending is not None and (
            isinstance(pending, bool) or not isinstance(pending, int) or pending < 0
        ):
            return False
        if isinstance(resolved, bool) or not isinstance(resolved, int) or resolved < 0:
            return False
        if pending is None and resolved != 0:
            return False
        if pending is not None and resolved > pending:
            return False

        if self.phase is TurnStartPhase.UNTAP_SELECTION:
            return not self.silent_skill_pending and pending is None and resolved == 0
        if self.phase is TurnStartPhase.SILENT_SKILL_RESOLUTION:
            return bool(self.silent_skill_pending) and pending is None and resolved == 0
        if self.phase is TurnStartPhase.TURN_START_TRIGGER_COLLECTION:
            return not self.silent_skill_pending and pending is None and resolved == 0
        if self.phase is TurnStartPhase.TURN_START_TRIGGER_RESOLUTION:
            return not self.silent_skill_pending and pending is not None and pending > 0 and resolved < pending
        if self.phase is TurnStartPhase.COMPLETE:
            return not self.silent_skill_pending and (
                pending is None or resolved == pending
            )
        return False

    def _unknown(self, reason: str) -> RuleDecision:
        return RuleDecision(DecisionStatus.UNKNOWN, reason, _SOURCE)

    def submit_untap_result(self, result: TurnStartUntapResult) -> tuple["TurnStartFlow", RuleDecision]:
        if not self._valid_state():
            return self, self._unknown("ターン開始フローの内部状態が不正です")
        if self.phase is not TurnStartPhase.UNTAP_SELECTION:
            return self, self._unknown("アンタップ選択を受け付ける段階ではありません")
        if not isinstance(result, TurnStartUntapResult) or not isinstance(result.decision, RuleDecision):
            return self, self._unknown("アンタップ結果の型を確認できません")
        if result.decision.status is not DecisionStatus.LEGAL:
            return self, self._unknown("合法性が確認されたアンタップ結果ではありません")
        if (
            not isinstance(result.untap_card_ids, tuple)
            or not isinstance(result.silent_skill_trigger_card_ids, tuple)
            or any(not isinstance(item, str) or not item.strip()
                   for item in result.untap_card_ids + result.silent_skill_trigger_card_ids)
            or len(set(result.untap_card_ids)) != len(result.untap_card_ids)
            or len(set(result.silent_skill_trigger_card_ids)) != len(result.silent_skill_trigger_card_ids)
            or set(result.untap_card_ids) & set(result.silent_skill_trigger_card_ids)
        ):
            return self, self._unknown("アンタップ結果のカードIDが不正または重複しています")
        pending = result.silent_skill_trigger_card_ids
        next_phase = TurnStartPhase.SILENT_SKILL_RESOLUTION if pending else TurnStartPhase.TURN_START_TRIGGER_COLLECTION
        return TurnStartFlow(next_phase, pending), RuleDecision(DecisionStatus.LEGAL, "アンタップ段階を完了し、次の処理段階へ移行", _SOURCE)

    def resolve_silent_skill(self, card_id: str, *, effect_resolution_confirmed: bool) -> tuple["TurnStartFlow", RuleDecision]:
        if not self._valid_state():
            return self, self._unknown("ターン開始フローの内部状態が不正です")
        if self.phase is not TurnStartPhase.SILENT_SKILL_RESOLUTION:
            return self, self._unknown("サイレントスキル解決段階ではありません")
        if not isinstance(effect_resolution_confirmed, bool):
            return self, self._unknown("サイレントスキルの解決確認情報が不正です")
        if not effect_resolution_confirmed:
            return self, self._unknown("サイレントスキル効果の解決完了が確認されていません")
        if not isinstance(card_id, str) or not card_id.strip() or card_id not in self.silent_skill_pending:
            return self, self._unknown("待機中のサイレントスキルを確認できません")
        remaining = tuple(item for item in self.silent_skill_pending if item != card_id)
        phase = TurnStartPhase.SILENT_SKILL_RESOLUTION if remaining else TurnStartPhase.TURN_START_TRIGGER_COLLECTION
        return TurnStartFlow(phase, remaining), RuleDecision(DecisionStatus.LEGAL, "サイレントスキルの解決完了を記録", _SOURCE)

    def collect_turn_start_triggers(
        self, *, count: int, detection_complete: bool, eligibility_verified: bool
    ) -> tuple["TurnStartFlow", RuleDecision]:
        if not self._valid_state():
            return self, self._unknown("ターン開始フローの内部状態が不正です")
        if self.phase is not TurnStartPhase.TURN_START_TRIGGER_COLLECTION:
            return self, self._unknown("ターン開始時能力の収集段階ではありません")
        if not isinstance(detection_complete, bool) or not detection_complete:
            return self, self._unknown("ターン開始時能力を完全に検出できていません")
        if not isinstance(eligibility_verified, bool) or not eligibility_verified:
            return self, self._unknown("501.2aに基づく誘発可否の確認が完了していません")
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            return self, self._unknown("ターン開始時能力の待機数が不正です")
        phase = TurnStartPhase.TURN_START_TRIGGER_RESOLUTION if count else TurnStartPhase.COMPLETE
        return TurnStartFlow(phase, (), count, 0), RuleDecision(DecisionStatus.LEGAL, "ターン開始時能力の待機数を記録", _SOURCE)

    def resolve_turn_start_trigger(self, *, resolution_confirmed: bool) -> tuple["TurnStartFlow", RuleDecision]:
        if not self._valid_state():
            return self, self._unknown("ターン開始フローの内部状態が不正です")
        if self.phase is not TurnStartPhase.TURN_START_TRIGGER_RESOLUTION or self.turn_start_triggers_pending is None:
            return self, self._unknown("ターン開始時能力の解決段階ではありません")
        if not isinstance(resolution_confirmed, bool) or not resolution_confirmed:
            return self, self._unknown("能力の解決完了が確認されていません")
        resolved = self.turn_start_triggers_resolved + 1
        if resolved > self.turn_start_triggers_pending:
            return self, self._unknown("待機能力数を超えて解決しようとしています")
        phase = TurnStartPhase.COMPLETE if resolved == self.turn_start_triggers_pending else TurnStartPhase.TURN_START_TRIGGER_RESOLUTION
        return TurnStartFlow(phase, (), self.turn_start_triggers_pending, resolved), RuleDecision(DecisionStatus.LEGAL, "ターン開始時能力の解決完了を記録", _SOURCE)

"""Turn-start ordering coordinator (official rules 500.4, 501.1-501.2).

This coordinator tracks ordering gates only. It does not detect card abilities,
apply effects, or decide card-specific legality. Unknown facts must stop flow.
"""
from dataclasses import dataclass
from enum import Enum

from duelmasters_ai.rules import DecisionStatus, RuleDecision
from duelmasters_ai.rules.turn_start import TurnStartUntapResult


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

    def submit_untap_result(self, result: TurnStartUntapResult) -> tuple["TurnStartFlow", RuleDecision]:
        if self.phase is not TurnStartPhase.UNTAP_SELECTION:
            return self, RuleDecision(DecisionStatus.UNKNOWN, "アンタップ選択を受け付ける段階ではありません", "総合ゲームルール Ver.1.54 501.1")
        if result.decision.status is not DecisionStatus.LEGAL:
            return self, RuleDecision(DecisionStatus.UNKNOWN, "合法性が確認されたアンタップ結果ではありません", "総合ゲームルール Ver.1.54 501.1")
        pending = result.silent_skill_trigger_card_ids
        next_phase = TurnStartPhase.SILENT_SKILL_RESOLUTION if pending else TurnStartPhase.TURN_START_TRIGGER_COLLECTION
        return TurnStartFlow(next_phase, pending), RuleDecision(DecisionStatus.LEGAL, "アンタップ段階を完了し、次の処理段階へ移行", "総合ゲームルール Ver.1.54 501.1-501.1a")

    def resolve_silent_skill(self, card_id: str, *, effect_resolution_confirmed: bool) -> tuple["TurnStartFlow", RuleDecision]:
        if self.phase is not TurnStartPhase.SILENT_SKILL_RESOLUTION:
            return self, RuleDecision(DecisionStatus.UNKNOWN, "サイレントスキル解決段階ではありません", "総合ゲームルール Ver.1.54 501.1a")
        if not effect_resolution_confirmed:
            return self, RuleDecision(DecisionStatus.UNKNOWN, "サイレントスキル効果の解決完了が確認されていません", "総合ゲームルール Ver.1.54 501.1a")
        if card_id not in self.silent_skill_pending:
            return self, RuleDecision(DecisionStatus.UNKNOWN, "待機中のサイレントスキルを確認できません", "総合ゲームルール Ver.1.54 501.1a")
        remaining = tuple(item for item in self.silent_skill_pending if item != card_id)
        phase = TurnStartPhase.SILENT_SKILL_RESOLUTION if remaining else TurnStartPhase.TURN_START_TRIGGER_COLLECTION
        return TurnStartFlow(phase, remaining), RuleDecision(DecisionStatus.LEGAL, "サイレントスキルの解決完了を記録", "総合ゲームルール Ver.1.54 501.1a")

    def collect_turn_start_triggers(self, *, count: int, detection_complete: bool) -> tuple["TurnStartFlow", RuleDecision]:
        if self.phase is not TurnStartPhase.TURN_START_TRIGGER_COLLECTION:
            return self, RuleDecision(DecisionStatus.UNKNOWN, "ターン開始時能力の収集段階ではありません", "総合ゲームルール Ver.1.54 501.2")
        if not detection_complete or count < 0:
            return self, RuleDecision(DecisionStatus.UNKNOWN, "ターン開始時能力を完全に検出できていません", "総合ゲームルール Ver.1.54 501.2")
        phase = TurnStartPhase.TURN_START_TRIGGER_RESOLUTION if count else TurnStartPhase.COMPLETE
        return TurnStartFlow(phase, (), count, 0), RuleDecision(DecisionStatus.LEGAL, "ターン開始時能力の待機数を記録", "総合ゲームルール Ver.1.54 501.2")

    def resolve_turn_start_trigger(self, *, resolution_confirmed: bool) -> tuple["TurnStartFlow", RuleDecision]:
        if self.phase is not TurnStartPhase.TURN_START_TRIGGER_RESOLUTION or self.turn_start_triggers_pending is None:
            return self, RuleDecision(DecisionStatus.UNKNOWN, "ターン開始時能力の解決段階ではありません", "総合ゲームルール Ver.1.54 501.2")
        if not resolution_confirmed:
            return self, RuleDecision(DecisionStatus.UNKNOWN, "能力の解決完了が確認されていません", "総合ゲームルール Ver.1.54 501.2")
        resolved = self.turn_start_triggers_resolved + 1
        if resolved > self.turn_start_triggers_pending:
            return self, RuleDecision(DecisionStatus.UNKNOWN, "待機能力数を超えて解決しようとしています", "総合ゲームルール Ver.1.54 501.2")
        phase = TurnStartPhase.COMPLETE if resolved == self.turn_start_triggers_pending else TurnStartPhase.TURN_START_TRIGGER_RESOLUTION
        return TurnStartFlow(phase, (), self.turn_start_triggers_pending, resolved), RuleDecision(DecisionStatus.LEGAL, "ターン開始時能力の解決完了を記録", "総合ゲームルール Ver.1.54 501.2")

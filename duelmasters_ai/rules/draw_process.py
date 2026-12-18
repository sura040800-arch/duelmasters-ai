"""Explicit single-card draw processing sequence.

Official Comprehensive Game Rules Ver.1.54: 114.1-114.6a.
This is a control-flow model only. It does not discover replacement effects,
triggered abilities, or move cards; callers must provide verified facts.
"""
from dataclasses import dataclass
from enum import Enum

from duelmasters_ai.rules import DecisionStatus, RuleDecision


class DrawPhase(str, Enum):
    REPLACEMENT_CHECK = "replacement_check"
    DRAW_TRIGGER_RESOLUTION = "draw_trigger_resolution"
    ADD_TO_HAND = "add_to_hand"
    COMPLETE = "complete"


@dataclass(frozen=True)
class DrawProcess:
    player_id: str
    phase: DrawPhase = DrawPhase.REPLACEMENT_CHECK
    card_actually_drawn: bool = False
    draw_triggers_pending: bool = False
    replacement_processed: bool = False

    def process_replacement(
        self, *, effects_checked: bool, replacement_applied: bool,
        replacement_result_draws_card: bool, deck_has_card: bool,
    ) -> tuple[RuleDecision, "DrawProcess"]:
        if self.phase != DrawPhase.REPLACEMENT_CHECK:
            return _unknown("置換確認の処理段階ではありません"), self
        if not self.player_id.strip() or not effects_checked:
            return _unknown("ドロー置換効果の確認が完了していません"), self
        if replacement_applied and replacement_result_draws_card and not deck_has_card:
            return _unknown("置換後に引くカードの供給元を確認できません"), self
        drew = replacement_result_draws_card if replacement_applied else deck_has_card
        updated = DrawProcess(
            player_id=self.player_id,
            phase=DrawPhase.DRAW_TRIGGER_RESOLUTION if drew else DrawPhase.COMPLETE,
            card_actually_drawn=drew,
            draw_triggers_pending=drew,
            replacement_processed=True,
        )
        reason = ("カードを引いたため誘発能力の解決へ進む" if drew else
                  "カードを実際には引いていないためドロー誘発は発生しない")
        return RuleDecision(DecisionStatus.LEGAL, reason,
                            "総合ゲームルール Ver.1.54 114.4-114.6a"), updated

    def finish_draw_triggers(self, *, all_triggers_resolved: bool) -> tuple[RuleDecision, "DrawProcess"]:
        if self.phase != DrawPhase.DRAW_TRIGGER_RESOLUTION:
            return _unknown("ドロー誘発能力の解決段階ではありません"), self
        if not all_triggers_resolved:
            return _unknown("ドロー誘発能力が未解決です"), self
        updated = DrawProcess(self.player_id, DrawPhase.ADD_TO_HAND, True, False, True)
        return RuleDecision(DecisionStatus.LEGAL,
                            "ドロー誘発能力の解決完了。手札への移動へ進む",
                            "総合ゲームルール Ver.1.54 114.5"), updated

    def finish_add_to_hand(self, *, card_moved_to_hand: bool) -> tuple[RuleDecision, "DrawProcess"]:
        if self.phase != DrawPhase.ADD_TO_HAND:
            return _unknown("手札への移動段階ではありません"), self
        if not card_moved_to_hand:
            return _unknown("引いたカードの手札への移動が確認できません"), self
        updated = DrawProcess(self.player_id, DrawPhase.COMPLETE, True, False, True)
        return RuleDecision(DecisionStatus.LEGAL, "カードを手札に加え、ドロー処理完了",
                            "総合ゲームルール Ver.1.54 114.1, 114.5"), updated


def _unknown(reason: str) -> RuleDecision:
    return RuleDecision(DecisionStatus.UNKNOWN, reason,
                        "総合ゲームルール Ver.1.54 114.1-114.6a")

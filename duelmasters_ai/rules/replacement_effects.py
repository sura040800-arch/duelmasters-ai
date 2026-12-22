"""Fail-closed replacement-effect selection for Comprehensive Rules 609.3 and 609.8.

This module enforces only the general event/ordering constraints:
- a replacement effect applies at most once to each event (609.3);
- turn player's applicable replacement effects take priority (609.8);
- if one player controls multiple applicable replacements, that player chooses (609.8).

It does not implement the spell self-replacement priority in 609.8a or the
simultaneous-multiple-events procedure in 609.9/609.9a-609.9b. It also does
not parse card text, discover applicability, or invent the resulting event.
Those facts must be supplied by a separately verified card/rule layer.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 609.3 / 609.8"


class ReplacementEventStatus(str, Enum):
    OPEN = "open"
    REPLACED = "replaced"
    COMPLETED = "completed"


@dataclass(frozen=True)
class ReplacementCandidate:
    replacement_id: str
    controller_id: str
    source_card_instance_id: str
    applicability_reference: str
    # Verified by the card/rule layer: this spell replaces its own movement.
    is_spell_self_replacement: bool = False


@dataclass(frozen=True)
class ReplacementEvent:
    event_id: str
    subject_instance_id: str
    event_description: str
    status: ReplacementEventStatus = ReplacementEventStatus.OPEN
    applied_replacement_id: str | None = None
    resulting_event_description: str | None = None


@dataclass(frozen=True)
class ReplacementWindow:
    turn_player_id: str
    non_turn_player_id: str
    event: ReplacementEvent
    candidates: tuple[ReplacementCandidate, ...] = ()

    def __post_init__(self) -> None:
        if not self.turn_player_id.strip() or not self.non_turn_player_id.strip():
            raise ValueError("プレイヤーIDは空にできません")
        if self.turn_player_id == self.non_turn_player_id:
            raise ValueError("ターンプレイヤーと非ターンプレイヤーは異なる必要があります")
        ids = [item.replacement_id for item in self.candidates]
        if len(ids) != len(set(ids)):
            raise ValueError("replacement_id は重複できません")
        if self.event.status is ReplacementEventStatus.OPEN:
            if self.event.applied_replacement_id is not None:
                raise ValueError("未置換イベントに適用済み置換効果は記録できません")
        elif self.event.status is ReplacementEventStatus.REPLACED and self.event.applied_replacement_id is None:
            raise ValueError("置換済みイベントには適用した置換効果IDが必要です")
        elif self.event.status is ReplacementEventStatus.COMPLETED and self.event.applied_replacement_id is not None:
            raise ValueError("通常完了イベントに置換効果IDは記録できません")

    def register_candidate(
        self,
        replacement_id: str,
        controller_id: str,
        source_card_instance_id: str,
        *,
        applicability_verified: bool,
        applicability_reference: str | None,
        is_spell_self_replacement: bool = False,
    ) -> tuple[RuleDecision, "ReplacementWindow"]:
        if self.event.status is not ReplacementEventStatus.OPEN:
            return _stop(DecisionStatus.UNKNOWN, "既に置換された、または完了したイベントには候補を追加できません"), self
        if not applicability_verified or not applicability_reference or not applicability_reference.strip():
            return _stop(DecisionStatus.UNKNOWN, "置換効果の適用可否を公式根拠で確認できていません"), self
        if not all(x.strip() for x in (replacement_id, source_card_instance_id)):
            return _stop(DecisionStatus.UNKNOWN, "置換効果または発生源カードを特定できません"), self
        if controller_id not in (self.turn_player_id, self.non_turn_player_id):
            return _stop(DecisionStatus.UNKNOWN, "置換効果のコントローラーを特定できません"), self
        if any(x.replacement_id == replacement_id for x in self.candidates):
            return _stop(DecisionStatus.UNKNOWN, "置換効果IDが重複しています"), self
        if type(is_spell_self_replacement) is not bool:
            return _stop(DecisionStatus.UNKNOWN, "呪文自身の移動を置換する効果か確認できません"), self
        item = ReplacementCandidate(replacement_id, controller_id, source_card_instance_id, applicability_reference, is_spell_self_replacement)
        updated = ReplacementWindow(self.turn_player_id, self.non_turn_player_id, self.event, self.candidates + (item,))
        return RuleDecision(DecisionStatus.LEGAL, "適用可能と確認済みの置換効果を登録しました", SOURCE), updated

    def eligible_choices(self) -> tuple[RuleDecision, tuple[str, ...]]:
        if self.event.status is not ReplacementEventStatus.OPEN:
            return _stop(DecisionStatus.UNKNOWN, "このイベントには新たな置換効果を適用できません"), ()
        # Rule 609.8a: a spell's own movement replacement takes priority.
        spell_self = tuple(x.replacement_id for x in self.candidates if x.is_spell_self_replacement)
        if spell_self:
            return RuleDecision(DecisionStatus.LEGAL, "総合ルール609.8aにより呪文自身の移動を置換する効果を優先します", SOURCE), spell_self
        active = tuple(x.replacement_id for x in self.candidates if x.controller_id == self.turn_player_id)
        if active:
            return RuleDecision(DecisionStatus.LEGAL, "ターンプレイヤーの置換効果から選択します", SOURCE), active
        nonactive = tuple(x.replacement_id for x in self.candidates if x.controller_id == self.non_turn_player_id)
        return RuleDecision(DecisionStatus.LEGAL, "非ターンプレイヤーの置換効果から選択します", SOURCE), nonactive

    def apply(
        self,
        replacement_id: str,
        *,
        replacement_outcome_verified: bool,
        resulting_event_description: str | None,
    ) -> tuple[RuleDecision, "ReplacementWindow"]:
        decision, choices = self.eligible_choices()
        if decision.status is not DecisionStatus.LEGAL:
            return decision, self
        if replacement_id not in choices:
            return _stop(DecisionStatus.ILLEGAL, "現在のルール順で選択できない置換効果です"), self
        if not replacement_outcome_verified or not resulting_event_description or not resulting_event_description.strip():
            return _stop(DecisionStatus.UNKNOWN, "置換後のイベント内容が公式根拠で確認できていません"), self
        event = ReplacementEvent(
            self.event.event_id,
            self.event.subject_instance_id,
            self.event.event_description,
            ReplacementEventStatus.REPLACED,
            replacement_id,
            resulting_event_description,
        )
        updated = ReplacementWindow(self.turn_player_id, self.non_turn_player_id, event, self.candidates)
        return RuleDecision(DecisionStatus.LEGAL, "このイベントに置換効果を1つ適用しました", SOURCE), updated

    def complete_unreplaced_event(self) -> tuple[RuleDecision, "ReplacementWindow"]:
        if self.event.status is not ReplacementEventStatus.OPEN:
            return _stop(DecisionStatus.UNKNOWN, "未置換イベントとして完了できません"), self
        event = ReplacementEvent(
            self.event.event_id,
            self.event.subject_instance_id,
            self.event.event_description,
            ReplacementEventStatus.COMPLETED,
        )
        return RuleDecision(DecisionStatus.LEGAL, "置換なしでイベント完了を記録しました", SOURCE), ReplacementWindow(
            self.turn_player_id, self.non_turn_player_id, event, self.candidates
        )


def _stop(status: DecisionStatus, reason: str) -> RuleDecision:
    return RuleDecision(status, reason, SOURCE)

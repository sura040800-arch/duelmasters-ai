"""Fail-closed replacement-effect selection for rules 609.3, 609.8 and 609.9.

The module plans replacement choices only. It does not parse card text, discover
applicability, mutate game zones, or invent replacement outcomes. Those facts
must be supplied by a separately verified card/rule layer.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 609.3 / 609.8 / 609.9"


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
        if is_spell_self_replacement and source_card_instance_id != self.event.subject_instance_id:
            return _stop(DecisionStatus.UNKNOWN, "609.8aの呪文自身と移動対象イベントの同一性を確認できません"), self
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


@dataclass(frozen=True)
class MultiEventReplacementOption:
    """One verified replacement candidate applicable to one simultaneous event."""
    event_id: str
    candidate: ReplacementCandidate
    eligible_card_instance_ids: tuple[str, ...] = ()
    requires_card_selection: bool = False
    # Required to verify 609.8a for multi-event planning; None is UNKNOWN.
    event_subject_instance_id: str | None = None


@dataclass(frozen=True)
class MultiEventReplacementAssignment:
    event_id: str
    replacement_id: str
    selected_card_instance_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class MultiEventReplacementPlan:
    """Immutable decisions ready for a separately implemented simultaneous commit."""
    turn_player_assignments: tuple[MultiEventReplacementAssignment, ...]
    non_turn_player_assignments: tuple[MultiEventReplacementAssignment, ...]


@dataclass(frozen=True)
class MultiEventReplacementWindow:
    """Decision-only model for Comprehensive Rules 609.9/609.9a/609.9b."""
    turn_player_id: str
    non_turn_player_id: str
    event_ids: tuple[str, ...]
    options: tuple[MultiEventReplacementOption, ...]
    turn_player_assignments: tuple[MultiEventReplacementAssignment, ...] = ()
    non_turn_player_assignments: tuple[MultiEventReplacementAssignment, ...] = ()
    turn_player_locked: bool = False
    non_turn_player_locked: bool = False

    def __post_init__(self) -> None:
        if (not self.turn_player_id.strip() or not self.non_turn_player_id.strip()
                or self.turn_player_id == self.non_turn_player_id):
            raise ValueError("プレイヤーIDが不正です")
        if not self.event_ids or len(self.event_ids) != len(set(self.event_ids)):
            raise ValueError("同時イベントIDが空または重複しています")
        if any(not value.strip() for value in self.event_ids):
            raise ValueError("イベントIDは空にできません")
        if any(option.event_id not in self.event_ids for option in self.options):
            raise ValueError("候補が対象イベント一覧に含まれていません")
        if len({(o.event_id, o.candidate.replacement_id) for o in self.options}) != len(self.options):
            raise ValueError("同一イベント内の置換候補IDが重複しています")

    def _record(self, player_id: str, event_id: str, replacement_id: str,
                selected_card_instance_ids: tuple[str, ...]) -> tuple[RuleDecision, "MultiEventReplacementWindow"]:
        if player_id not in (self.turn_player_id, self.non_turn_player_id):
            return _stop(DecisionStatus.UNKNOWN, "選択プレイヤーを確認できません"), self
        # A player's lock is final. No assignments may be added after either
        # player's confirmation, including after both players have locked.
        if player_id == self.turn_player_id and self.turn_player_locked:
            return _stop(DecisionStatus.UNKNOWN, "ターンプレイヤーの選択は確定済みです"), self
        if player_id == self.non_turn_player_id and not self.turn_player_locked:
            return _stop(DecisionStatus.UNKNOWN, "609.9aによりターンプレイヤーの選択確定が先です"), self
        if player_id == self.non_turn_player_id and self.non_turn_player_locked:
            return _stop(DecisionStatus.UNKNOWN, "非ターンプレイヤーの選択は確定済みです"), self
        if not isinstance(event_id, str) or event_id not in self.event_ids:
            return _stop(DecisionStatus.UNKNOWN, "対象イベントを特定できません"), self
        if not isinstance(selected_card_instance_ids, tuple) or any(
            not isinstance(value, str) or not value.strip() for value in selected_card_instance_ids
        ) or len(selected_card_instance_ids) != len(set(selected_card_instance_ids)):
            return _stop(DecisionStatus.UNKNOWN, "置換処理で選ぶカードIDが不正です"), self
        prior = self.turn_player_assignments + self.non_turn_player_assignments
        if any(item.event_id == event_id for item in prior):
            return _stop(DecisionStatus.ILLEGAL, "このイベントには既に置換効果が割り当てられています"), self
        event_options = tuple(option for option in self.options if option.event_id == event_id)
        spell_self_options = tuple(
            option for option in event_options
            if type(option.candidate.is_spell_self_replacement) is not bool
            or option.candidate.is_spell_self_replacement
        )
        if any(
            not isinstance(option.event_subject_instance_id, str)
            or not option.event_subject_instance_id.strip()
            or option.event_subject_instance_id != option.candidate.source_card_instance_id
            for option in spell_self_options
        ):
            return _stop(DecisionStatus.UNKNOWN,
                         "609.8aの呪文とイベント対象カードの同一性を確認できません"), self
        option = next((o for o in event_options
                       if o.candidate.replacement_id == replacement_id), None)
        if option is None or option.candidate.controller_id != player_id:
            return _stop(DecisionStatus.ILLEGAL, "このプレイヤーがこのイベントに適用できる確認済み候補ではありません"), self
        if spell_self_options and option not in spell_self_options:
            return _stop(DecisionStatus.ILLEGAL,
                         "609.8aにより呪文自身の移動を置換する効果を先に適用する必要があります"), self
        if (type(option.requires_card_selection) is not bool
                or not isinstance(option.eligible_card_instance_ids, tuple)
                or any(not isinstance(value, str) or not value.strip()
                       for value in option.eligible_card_instance_ids)
                or len(set(option.eligible_card_instance_ids)) != len(option.eligible_card_instance_ids)):
            return _stop(DecisionStatus.UNKNOWN, "置換候補のカード選択情報が不正です"), self
        if option.requires_card_selection:
            if not selected_card_instance_ids:
                return _stop(DecisionStatus.UNKNOWN, "置換効果が影響するカードの選択が必要です"), self
            if any(value not in option.eligible_card_instance_ids for value in selected_card_instance_ids):
                return _stop(DecisionStatus.ILLEGAL, "選択カードが確認済み候補に含まれていません"), self
        elif selected_card_instance_ids:
            return _stop(DecisionStatus.UNKNOWN, "カード選択が必要か確認されていません"), self
        already_selected = {
            value for item in prior for value in item.selected_card_instance_ids
        }
        if any(value in already_selected for value in selected_card_instance_ids):
            return _stop(DecisionStatus.ILLEGAL, "609.9bにより別の置換効果で選択済みのカードは再選択できません"), self
        assignment = MultiEventReplacementAssignment(event_id, replacement_id, selected_card_instance_ids)
        if player_id == self.turn_player_id:
            updated = MultiEventReplacementWindow(
                self.turn_player_id, self.non_turn_player_id, self.event_ids, self.options,
                self.turn_player_assignments + (assignment,), self.non_turn_player_assignments,
                self.turn_player_locked, self.non_turn_player_locked,
            )
        else:
            updated = MultiEventReplacementWindow(
                self.turn_player_id, self.non_turn_player_id, self.event_ids, self.options,
                self.turn_player_assignments, self.non_turn_player_assignments + (assignment,),
                self.turn_player_locked, self.non_turn_player_locked,
            )
        return RuleDecision(DecisionStatus.LEGAL, "同時イベントへの置換割り当てを記録しました（まだ適用していません）", SOURCE), updated

    def assign_turn_player(self, event_id: str, replacement_id: str,
                           selected_card_instance_ids: tuple[str, ...] = ()) -> tuple[RuleDecision, "MultiEventReplacementWindow"]:
        return self._record(self.turn_player_id, event_id, replacement_id, selected_card_instance_ids)

    def lock_turn_player(self) -> tuple[RuleDecision, "MultiEventReplacementWindow"]:
        if self.turn_player_locked:
            return _stop(DecisionStatus.UNKNOWN, "ターンプレイヤーの選択は既に確定済みです"), self
        updated = MultiEventReplacementWindow(
            self.turn_player_id, self.non_turn_player_id, self.event_ids, self.options,
            self.turn_player_assignments, self.non_turn_player_assignments, True, self.non_turn_player_locked,
        )
        return RuleDecision(DecisionStatus.LEGAL, "ターンプレイヤーの置換割り当てを確定しました", SOURCE), updated

    def assign_non_turn_player(self, event_id: str, replacement_id: str,
                               selected_card_instance_ids: tuple[str, ...] = ()) -> tuple[RuleDecision, "MultiEventReplacementWindow"]:
        return self._record(self.non_turn_player_id, event_id, replacement_id, selected_card_instance_ids)

    def lock_non_turn_player(self) -> tuple[RuleDecision, "MultiEventReplacementWindow"]:
        if not self.turn_player_locked:
            return _stop(DecisionStatus.UNKNOWN, "ターンプレイヤーの選択確定が先です"), self
        if self.non_turn_player_locked:
            return _stop(DecisionStatus.UNKNOWN, "非ターンプレイヤーの選択は既に確定済みです"), self
        updated = MultiEventReplacementWindow(
            self.turn_player_id, self.non_turn_player_id, self.event_ids, self.options,
            self.turn_player_assignments, self.non_turn_player_assignments, True, True,
        )
        return RuleDecision(DecisionStatus.LEGAL, "非ターンプレイヤーの置換割り当てを確定しました", SOURCE), updated

    def finalize(self) -> tuple[RuleDecision, MultiEventReplacementPlan | None]:
        if type(self.turn_player_locked) is not bool or type(self.non_turn_player_locked) is not bool:
            return _stop(DecisionStatus.UNKNOWN, "選択確定フラグが不正です"), None
        if not self.turn_player_locked or not self.non_turn_player_locked:
            return _stop(DecisionStatus.UNKNOWN, "両プレイヤーの選択が確定していません"), None
        if (not isinstance(self.turn_player_id, str) or not self.turn_player_id.strip()
                or not isinstance(self.non_turn_player_id, str) or not self.non_turn_player_id.strip()
                or self.turn_player_id == self.non_turn_player_id
                or not isinstance(self.event_ids, tuple)
                or not self.event_ids
                or any(not isinstance(value, str) or not value.strip() for value in self.event_ids)
                or len(set(self.event_ids)) != len(self.event_ids)
                or not isinstance(self.options, tuple)
                or not isinstance(self.turn_player_assignments, tuple)
                or not isinstance(self.non_turn_player_assignments, tuple)):
            return _stop(DecisionStatus.UNKNOWN, "同時置換ウィンドウの基本データが不正です"), None
        if any(
            not isinstance(option, MultiEventReplacementOption)
            or not isinstance(option.event_id, str) or option.event_id not in self.event_ids
            or not isinstance(option.candidate, ReplacementCandidate)
            or not isinstance(option.candidate.replacement_id, str)
            or not option.candidate.replacement_id.strip()
            or option.candidate.controller_id not in (self.turn_player_id, self.non_turn_player_id)
            or not isinstance(option.candidate.source_card_instance_id, str)
            or not option.candidate.source_card_instance_id.strip()
            or not isinstance(option.candidate.applicability_reference, str)
            or not option.candidate.applicability_reference.strip()
            or type(option.candidate.is_spell_self_replacement) is not bool
            or type(option.requires_card_selection) is not bool
            or not isinstance(option.eligible_card_instance_ids, tuple)
            or any(not isinstance(value, str) or not value.strip()
                   for value in option.eligible_card_instance_ids)
            or len(set(option.eligible_card_instance_ids)) != len(option.eligible_card_instance_ids)
            for option in self.options
        ):
            return _stop(DecisionStatus.UNKNOWN, "置換候補の検証済みデータが不正です"), None
        if len({(option.event_id, option.candidate.replacement_id)
                for option in self.options}) != len(self.options):
            return _stop(DecisionStatus.UNKNOWN, "同一イベント内の置換候補IDが重複しています"), None
        assignments = self.turn_player_assignments + self.non_turn_player_assignments
        if any(not isinstance(item, MultiEventReplacementAssignment) for item in assignments):
            return _stop(DecisionStatus.UNKNOWN, "置換割り当てデータが不正です"), None
        if len({item.event_id for item in assignments}) != len(assignments):
            return _stop(DecisionStatus.UNKNOWN, "同一イベントに複数の置換割り当てがあります"), None
        selected_cards: set[str] = set()
        for player_id, player_assignments in (
            (self.turn_player_id, self.turn_player_assignments),
            (self.non_turn_player_id, self.non_turn_player_assignments),
        ):
            if not isinstance(player_assignments, tuple):
                return _stop(DecisionStatus.UNKNOWN, "置換割り当て一覧が不正です"), None
            for item in player_assignments:
                if (not isinstance(item.event_id, str) or item.event_id not in self.event_ids
                        or not isinstance(item.replacement_id, str) or not item.replacement_id.strip()
                        or not isinstance(item.selected_card_instance_ids, tuple)):
                    return _stop(DecisionStatus.UNKNOWN, "置換割り当ての識別情報が不正です"), None
                option = next((o for o in self.options
                               if o.event_id == item.event_id
                               and o.candidate.replacement_id == item.replacement_id), None)
                if option is None or option.candidate.controller_id != player_id:
                    return _stop(DecisionStatus.UNKNOWN, "割り当てと確認済み候補の対応を検証できません"), None
                if type(option.requires_card_selection) is not bool:
                    return _stop(DecisionStatus.UNKNOWN, "カード選択要否を検証できません"), None
                chosen = item.selected_card_instance_ids
                if (any(not isinstance(value, str) or not value.strip() for value in chosen)
                        or len(chosen) != len(set(chosen))):
                    return _stop(DecisionStatus.UNKNOWN, "選択カードIDが不正です"), None
                event_options = tuple(
                    candidate for candidate in self.options if candidate.event_id == item.event_id
                )
                spell_self_options = tuple(
                    candidate for candidate in event_options
                    if type(candidate.candidate.is_spell_self_replacement) is not bool
                    or candidate.candidate.is_spell_self_replacement
                )
                if any(
                    not isinstance(candidate.event_subject_instance_id, str)
                    or not candidate.event_subject_instance_id.strip()
                    or candidate.event_subject_instance_id != candidate.candidate.source_card_instance_id
                    for candidate in spell_self_options
                ):
                    return _stop(DecisionStatus.UNKNOWN,
                                 "609.8aの呪文とイベント対象カードの同一性を確認できません"), None
                if spell_self_options and option not in spell_self_options:
                    return _stop(DecisionStatus.UNKNOWN,
                                 "609.8aの優先順位に反する置換割り当てです"), None
                if option.requires_card_selection:
                    if not chosen or any(value not in option.eligible_card_instance_ids for value in chosen):
                        return _stop(DecisionStatus.UNKNOWN, "選択カードが確認済み候補と一致しません"), None
                elif chosen:
                    return _stop(DecisionStatus.UNKNOWN, "カード選択不要の候補に選択カードが記録されています"), None
                if selected_cards.intersection(chosen):
                    return _stop(DecisionStatus.UNKNOWN, "609.9bのカード重複選択を検出しました"), None
                selected_cards.update(chosen)
        return RuleDecision(DecisionStatus.LEGAL, "全イベントの置換割り当てが検証・確定しました。同時適用は別処理です", SOURCE), MultiEventReplacementPlan(
            self.turn_player_assignments, self.non_turn_player_assignments
        )

"""Turn-start trigger eligibility and ordering (Comprehensive Rules Ver.1.55, 501.2-501.2a).

This policy is deliberately scoped to the turn-start step. It does not discover
card abilities or zone changes; callers must supply complete, verified facts.
"""
from dataclasses import dataclass

from .status import DecisionStatus, RuleDecision
from .triggers import PendingTrigger, TriggerQueue, TriggerStatus

SOURCE = "総合ゲームルール Ver.1.55 501.2-501.2a"


@dataclass(frozen=True)
class TurnStartTriggerCandidate:
    """A possible turn-start trigger plus verified 501.2a timing evidence.

    True means the source card entered a zone where this ability triggers
    during the current turn-start step, so this ability does not trigger now.
    None means the movement timing is unknown and must fail closed.
    """
    trigger: PendingTrigger
    source_entered_trigger_zone_during_step: bool | None


@dataclass(frozen=True)
class TurnStartTriggerResult:
    queue: TriggerQueue
    decision: RuleDecision


def collect_eligible_turn_start_triggers(
    candidates: tuple[TurnStartTriggerCandidate, ...],
    *,
    detection_complete: bool,
) -> TurnStartTriggerResult:
    """Apply 501.2a before placing turn-start abilities in the pending queue."""
    empty = TriggerQueue()
    if not isinstance(detection_complete, bool) or not detection_complete:
        return TurnStartTriggerResult(empty, RuleDecision(
            DecisionStatus.UNKNOWN, "ターン開始時能力の検出が完了していません", SOURCE))
    if not isinstance(candidates, tuple):
        return TurnStartTriggerResult(empty, RuleDecision(
            DecisionStatus.UNKNOWN, "ターン開始時能力候補の形式が不正です", SOURCE))

    seen_ids: set[str] = set()
    eligible: list[PendingTrigger] = []
    for candidate in candidates:
        if not isinstance(candidate, TurnStartTriggerCandidate):
            return TurnStartTriggerResult(empty, RuleDecision(
                DecisionStatus.UNKNOWN, "ターン開始時能力候補の型を確認できません", SOURCE))
        trigger = candidate.trigger
        if not isinstance(trigger, PendingTrigger) or trigger.status is not TriggerStatus.PENDING:
            return TurnStartTriggerResult(empty, RuleDecision(
                DecisionStatus.UNKNOWN, "待機候補の能力情報が不正です", SOURCE))
        fields = (trigger.trigger_id, trigger.controller_id, trigger.source_card_id, trigger.rule_reference)
        if any(not isinstance(value, str) or not value.strip() for value in fields):
            return TurnStartTriggerResult(empty, RuleDecision(
                DecisionStatus.UNKNOWN, "待機候補の識別情報が不正です", SOURCE))
        entered = candidate.source_entered_trigger_zone_during_step
        if not isinstance(entered, bool):
            return TurnStartTriggerResult(empty, RuleDecision(
                DecisionStatus.UNKNOWN, "能力が誘発するゾーンへの移動時点を確認できません", SOURCE))
        if trigger.trigger_id in seen_ids:
            return TurnStartTriggerResult(empty, RuleDecision(
                DecisionStatus.UNKNOWN, "能力候補IDが重複しています", SOURCE))
        seen_ids.add(trigger.trigger_id)
        if not entered:
            eligible.append(trigger)

    return TurnStartTriggerResult(
        TriggerQueue(tuple(eligible)),
        RuleDecision(DecisionStatus.LEGAL, "501.2aに基づく誘発可否を確認しました", SOURCE),
    )


def declare_turn_start_trigger(
    queue: TriggerQueue,
    trigger_id: str,
    *,
    turn_player_id: str,
    non_turn_player_id: str,
) -> TurnStartTriggerResult:
    """Declare one eligible trigger, enforcing turn-player-first ordering."""
    if (
        not isinstance(turn_player_id, str)
        or not isinstance(non_turn_player_id, str)
        or not turn_player_id.strip()
        or not non_turn_player_id.strip()
        or turn_player_id == non_turn_player_id
    ):
        return TurnStartTriggerResult(queue, RuleDecision(
            DecisionStatus.UNKNOWN, "両プレイヤーを正しく特定できません", SOURCE))

    outstanding = [t for t in queue.triggers if t.status is not TriggerStatus.RESOLVED]
    if any(t.status is TriggerStatus.DECLARED for t in outstanding):
        return TurnStartTriggerResult(queue, RuleDecision(
            DecisionStatus.UNKNOWN, "先に宣言した能力の解決完了を記録してください", SOURCE))

    turn_pending = [t for t in outstanding if t.controller_id == turn_player_id]
    chosen = next((t for t in outstanding if t.trigger_id == trigger_id), None)
    if chosen is None or chosen.status is not TriggerStatus.PENDING:
        return TurnStartTriggerResult(queue, RuleDecision(
            DecisionStatus.UNKNOWN, "指定された待機中能力を確認できません", SOURCE))
    if turn_pending:
        if chosen.controller_id != turn_player_id:
            return TurnStartTriggerResult(queue, RuleDecision(
                DecisionStatus.ILLEGAL, "ターン・プレイヤー側の待機能力を先に解決します", SOURCE))
    elif chosen.controller_id != non_turn_player_id:
        return TurnStartTriggerResult(queue, RuleDecision(
            DecisionStatus.ILLEGAL, "非ターン・プレイヤー側の能力を確認できません", SOURCE))

    updated = tuple(
        PendingTrigger(t.trigger_id, t.controller_id, t.source_card_id,
                       t.rule_reference, TriggerStatus.DECLARED,
                       t.icon_ability_snapshots)
        if t.trigger_id == trigger_id else t
        for t in queue.triggers
    )
    return TurnStartTriggerResult(
        TriggerQueue(updated),
        RuleDecision(DecisionStatus.LEGAL, "ターン開始時能力の解決順を確認しました", SOURCE),
    )

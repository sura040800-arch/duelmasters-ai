"""Turn-start trigger ordering helpers (Comprehensive Rules Ver.1.54, 501.2).

This policy is deliberately scoped to the turn-start step. Other trigger
windows have their own ordering rules and must not use this helper.
"""
from dataclasses import dataclass

from .status import DecisionStatus, RuleDecision
from .triggers import PendingTrigger, TriggerQueue, TriggerStatus

SOURCE = "総合ゲームルール Ver.1.54 501.2"


@dataclass(frozen=True)
class TurnStartTriggerResult:
    queue: TriggerQueue
    decision: RuleDecision


def declare_turn_start_trigger(
    queue: TriggerQueue,
    trigger_id: str,
    *,
    turn_player_id: str,
    non_turn_player_id: str,
) -> TurnStartTriggerResult:
    """Declare one trigger, enforcing turn-player-first ordering for 501.2."""
    if not turn_player_id.strip() or not non_turn_player_id.strip() or turn_player_id == non_turn_player_id:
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
                       t.rule_reference, TriggerStatus.DECLARED)
        if t.trigger_id == trigger_id else t
        for t in queue.triggers
    )
    return TurnStartTriggerResult(
        TriggerQueue(updated),
        RuleDecision(DecisionStatus.LEGAL, "ターン開始時能力の解決順を確認しました", SOURCE),
    )

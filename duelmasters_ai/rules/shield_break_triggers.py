"""Verified pre-shield-break trigger collection (Comprehensive Rules 509.3-509.4).

This module does not parse card text. A complete scan and each event-time
eligibility/match fact must be supplied by a rules-aware caller.
"""
from dataclasses import dataclass

from duelmasters_ai.game.card_definition import AbilityDefinition, AbilityKind
from .status import DecisionStatus, RuleDecision
from .triggers import PendingTrigger, TriggerQueue
from .shield_break import ShieldBreakFlow, ShieldBreakPhase

SOURCE = "総合ゲームルール Ver.1.55 509.3-509.4 / 603.2-603.3"


@dataclass(frozen=True)
class PreShieldBreakTriggerCandidate:
    ability: AbilityDefinition
    source_element_id: str
    controller_id: str
    occurrence_index: int
    ability_active_at_trigger_event: bool
    trigger_timing_verified: bool
    trigger_timing_matched: bool


@dataclass(frozen=True)
class PreShieldBreakTriggerCollection:
    queue: TriggerQueue
    added_trigger_ids: tuple[str, ...]
    decision: RuleDecision


@dataclass(frozen=True)
class PreShieldBreakFlowCollection:
    flow: ShieldBreakFlow
    collection: PreShieldBreakTriggerCollection


def collect_pre_shield_break_triggers(
    *,
    queue: TriggerQueue,
    event_id: str,
    candidates: tuple[PreShieldBreakTriggerCandidate, ...],
    candidate_scan_complete: bool,
    turn_player_id: str,
    non_turn_player_id: str,
) -> PreShieldBreakTriggerCollection:
    """Queue every verified ability that triggered at the 509.3 window.

    One candidate represents one trigger occurrence. An ability that triggers
    before each shield break must therefore be supplied once per applicable
    break, with a distinct occurrence_index. The caller, not this collector,
    determines that multiplicity from the official text and event history.
    """
    def stop(reason: str) -> PreShieldBreakTriggerCollection:
        return PreShieldBreakTriggerCollection(
            queue, (), RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)
        )

    if not isinstance(queue, TriggerQueue):
        return stop("誘発待機キューを検証できません")
    if not isinstance(event_id, str) or not event_id.strip():
        return stop("シールドブレイクイベントIDが不正です")
    if type(candidate_scan_complete) is not bool or not candidate_scan_complete:
        return stop("509.3の全発生源・全能力の走査完了を確認できません")
    if (not isinstance(turn_player_id, str) or not turn_player_id.strip()
        or not isinstance(non_turn_player_id, str) or not non_turn_player_id.strip()
        or turn_player_id == non_turn_player_id):
        return stop("ターン・プレイヤーと非ターン・プレイヤーを特定できません")
    if not isinstance(candidates, tuple) or any(
        not isinstance(item, PreShieldBreakTriggerCandidate) for item in candidates
    ):
        return stop("ブレイク前能力候補の形式が不正です")

    additions = []
    local_ids = set()
    for item in candidates:
        ability = item.ability
        if not isinstance(ability, AbilityDefinition) or ability.validate():
            return stop("候補能力の定義を検証できません")
        if ability.kind is not AbilityKind.TRIGGERED:
            return stop("誘発型能力以外が候補に含まれています")
        if (not isinstance(item.source_element_id, str) or not item.source_element_id.strip()
            or not isinstance(item.controller_id, str) or item.controller_id not in
            (turn_player_id, non_turn_player_id)):
            return stop("能力の発生源またはコントローラーが不正です")
        if (type(item.occurrence_index) is not int or item.occurrence_index < 0):
            return stop("誘発発生回数の識別値が不正です")
        flags = (item.ability_active_at_trigger_event,
                 item.trigger_timing_verified, item.trigger_timing_matched)
        if any(type(flag) is not bool for flag in flags):
            return stop("誘発時点の能力有効性または誘発条件確認値が不正です")
        if not item.trigger_timing_verified:
            return stop("509.3『ブレイクする前』の誘発条件を確認できていません")
        if not item.ability_active_at_trigger_event or not item.trigger_timing_matched:
            continue
        trigger_id = (
            f"pre-shield-break:{event_id}:{item.source_element_id}:"
            f"{ability.ability_id}:{item.occurrence_index}"
        )
        if trigger_id in local_ids or any(x.trigger_id == trigger_id for x in queue.triggers):
            return stop("同一イベント・能力発生回数の誘発IDが重複しています")
        local_ids.add(trigger_id)
        additions.append(PendingTrigger(
            trigger_id=trigger_id,
            controller_id=item.controller_id,
            source_card_id=item.source_element_id,
            rule_reference=SOURCE,
        ))

    updated = queue
    try:
        for trigger in additions:
            updated = updated.add(trigger)
    except (TypeError, ValueError):
        return stop("ブレイク前能力を待機キューへ追加できません")
    return PreShieldBreakTriggerCollection(
        updated, tuple(x.trigger_id for x in additions),
        RuleDecision(DecisionStatus.LEGAL,
            f"509.3で誘発したブレイク前能力を{len(additions)}件待機状態にしました。解決順と効果処理は別段階です",
            SOURCE),
    )


def collect_pre_shield_break_triggers_into_flow(
    flow: ShieldBreakFlow,
    *,
    queue: TriggerQueue,
    event_id: str,
    candidates: tuple[PreShieldBreakTriggerCandidate, ...],
    candidate_scan_complete: bool,
    turn_player_id: str,
    non_turn_player_id: str,
) -> PreShieldBreakFlowCollection:
    """Connect the complete trigger scan to ShieldBreakFlow's wait count."""
    failed = PreShieldBreakTriggerCollection(
        queue, (), RuleDecision(DecisionStatus.UNKNOWN, "ブレイク前誘発を収集できません", SOURCE)
    )
    if flow.phase is not ShieldBreakPhase.PRE_BREAK_TRIGGERS:
        failed = PreShieldBreakTriggerCollection(
            queue, (), RuleDecision(DecisionStatus.UNKNOWN, "ブレイク前能力の収集段階ではありません", SOURCE)
        )
        return PreShieldBreakFlowCollection(flow, failed)
    result = collect_pre_shield_break_triggers(
        queue=queue, event_id=event_id, candidates=candidates,
        candidate_scan_complete=candidate_scan_complete,
        turn_player_id=turn_player_id, non_turn_player_id=non_turn_player_id,
    )
    if result.decision.status is not DecisionStatus.LEGAL:
        return PreShieldBreakFlowCollection(flow, result)
    updated_flow, decision = flow.collect_pre_break_triggers(
        detection_complete=True, count=len(result.added_trigger_ids)
    )
    if decision.status is not DecisionStatus.LEGAL:
        return PreShieldBreakFlowCollection(flow, PreShieldBreakTriggerCollection(
            queue, (), decision
        ))
    return PreShieldBreakFlowCollection(updated_flow, result)



def resolve_verified_pre_shield_break_trigger(
    flow: ShieldBreakFlow,
    queue: TriggerQueue,
    *,
    trigger_id: str,
    declaring_player_id: str,
    turn_player_id: str,
    non_turn_player_id: str,
    effect_resolution_confirmed: bool,
    newly_detected_count: int = 0,
):
    """Record one already-executed pre-break effect in 509.4 priority order.

    The rules engine must execute the card effect before setting
    effect_resolution_confirmed=True. This wrapper only validates declaration
    priority and synchronizes the trigger queue with ShieldBreakFlow.
    """
    if flow.phase is not ShieldBreakPhase.PRE_BREAK_TRIGGERS:
        return flow, queue, RuleDecision(
            DecisionStatus.UNKNOWN, "ブレイク前能力の解決段階ではありません", SOURCE
        )
    if type(effect_resolution_confirmed) is not bool or not effect_resolution_confirmed:
        return flow, queue, RuleDecision(
            DecisionStatus.UNKNOWN, "能力効果の実際の解決完了を確認できていません", SOURCE
        )
    if type(newly_detected_count) is not int or newly_detected_count < 0:
        return flow, queue, RuleDecision(
            DecisionStatus.UNKNOWN, "解決中に新たに誘発した能力数が不正です", SOURCE
        )
    declared, decision = queue.declare_in_turn_player_order(
        trigger_id,
        declaring_player_id=declaring_player_id,
        turn_player_id=turn_player_id,
        non_turn_player_id=non_turn_player_id,
    )
    if decision.status is not DecisionStatus.LEGAL:
        return flow, queue, decision
    resolved, decision = declared.mark_resolved(trigger_id)
    if decision.status is not DecisionStatus.LEGAL:
        return flow, queue, decision
    updated_flow, decision = flow.resolve_pre_break_trigger(
        resolution_confirmed=True,
        newly_detected_count=newly_detected_count,
    )
    if decision.status is not DecisionStatus.LEGAL:
        return flow, queue, decision
    return updated_flow, resolved, RuleDecision(
        DecisionStatus.LEGAL,
        "509.4のターン・プレイヤー優先を確認し、解決済み能力を待機キューとShieldBreakFlowへ反映しました",
        SOURCE,
    )

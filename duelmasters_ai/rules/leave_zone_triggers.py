"""Q&A 49942: an untapped source's leave-zone triggered ability still triggers.

This module only detects the specific event condition and queues the trigger.
It does not resolve the discard/draw effect or infer card text.
"""
from dataclasses import dataclass

from .status import DecisionStatus, RuleDecision
from .triggers import PendingTrigger, TriggerQueue

SOURCE = "公式Q&A 49942: https://dm.takaratomy.co.jp/rule/qa/49942/"


@dataclass(frozen=True)
class ElementDepartureEvent:
    event_id: str
    element_instance_id: str
    from_zone_id: str
    movement_verified: bool


@dataclass(frozen=True)
class LeaveZoneTriggerEvaluation:
    queue: TriggerQueue
    triggered: bool
    decision: RuleDecision


def evaluate_other_element_left_battle_zone_trigger(
    *,
    queue: TriggerQueue,
    trigger_id: str,
    controller_id: str,
    source_card_id: str,
    source_zone_at_event: str,
    turn_player_id: str,
    battle_zone_id: str,
    event: ElementDepartureEvent,
    event_detection_complete: bool,
) -> LeaveZoneTriggerEvaluation:
    """Queue an ability worded as 'during your turn, when another element leaves'.

    The source must be in the battle zone, the event must be a verified
    departure from that zone by a different physical element, and the ability
    controller must be the turn player. The source's tapped state is
    intentionally not an input: Q&A 49942 confirms tapping is irrelevant.
    """
    empty_result = LeaveZoneTriggerEvaluation(
        queue, False, RuleDecision(DecisionStatus.UNKNOWN, "誘発条件を確認できません", SOURCE)
    )
    if not isinstance(queue, TriggerQueue):
        return empty_result
    required = (
        trigger_id, controller_id, source_card_id, source_zone_at_event,
        turn_player_id, battle_zone_id,
    )
    if any(not isinstance(value, str) or not value.strip() for value in required):
        return empty_result
    if not isinstance(event, ElementDepartureEvent):
        return empty_result
    if (
        not isinstance(event.event_id, str) or not event.event_id.strip()
        or not isinstance(event.element_instance_id, str) or not event.element_instance_id.strip()
        or not isinstance(event.from_zone_id, str) or not event.from_zone_id.strip()
        or type(event.movement_verified) is not bool
        or type(event_detection_complete) is not bool
    ):
        return empty_result
    if not event_detection_complete or not event.movement_verified:
        return empty_result

    matches = (
        source_zone_at_event == battle_zone_id
        and turn_player_id == controller_id
        and event.from_zone_id == battle_zone_id
        and event.element_instance_id != source_card_id
    )
    if not matches:
        return LeaveZoneTriggerEvaluation(
            queue, False,
            RuleDecision(DecisionStatus.LEGAL, "確認済みの事実では誘発条件を満たしません", SOURCE),
        )

    try:
        pending = PendingTrigger(
            trigger_id=trigger_id,
            controller_id=controller_id,
            source_card_id=source_card_id,
            rule_reference=SOURCE,
        )
        updated = queue.add(pending)
    except (ValueError, AttributeError):
        return empty_result
    return LeaveZoneTriggerEvaluation(
        updated, True,
        RuleDecision(DecisionStatus.LEGAL, "他のエレメントが離れたため待機能力に追加しました（タップ状態は不問）", SOURCE),
    )

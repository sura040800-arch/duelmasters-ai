import unittest

from duelmasters_ai.rules.triggers import IconAbilitySnapshot, PendingTrigger, TriggerQueue, TriggerStatus
from duelmasters_ai.rules.turn_start_triggers import (
    TurnStartTriggerCandidate,
    collect_eligible_turn_start_triggers,
    declare_turn_start_trigger,
)
from duelmasters_ai.rules.status import DecisionStatus


def trigger(trigger_id, controller):
    return PendingTrigger(trigger_id, controller, "source-" + trigger_id, "501.2")


class TurnStartTriggerOrderTests(unittest.TestCase):
    def setUp(self):
        self.queue = TriggerQueue().add(trigger("a1", "active")).add(trigger("a2", "active")).add(trigger("n1", "nonactive"))

    def declare(self, queue, trigger_id):
        return declare_turn_start_trigger(
            queue, trigger_id, turn_player_id="active", non_turn_player_id="nonactive")

    def test_turn_player_may_choose_order_among_own_triggers(self):
        result = self.declare(self.queue, "a2")
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(next(t for t in result.queue.triggers if t.trigger_id == "a2").status,
                         TriggerStatus.DECLARED)

    def test_non_turn_player_waits_until_turn_players_triggers_are_resolved(self):
        result = self.declare(self.queue, "n1")
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.queue, self.queue)

    def test_only_one_trigger_can_be_declared_before_resolution(self):
        first = self.declare(self.queue, "a1")
        second = self.declare(first.queue, "a2")
        self.assertEqual(second.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(second.queue, first.queue)

    def test_non_turn_player_can_declare_after_turn_player_triggers_resolved(self):
        q = self.queue
        for trigger_id in ("a2", "a1"):
            result = self.declare(q, trigger_id)
            self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
            q = result.queue
            updated = tuple(
                t.with_status(TriggerStatus.RESOLVED)
                if t.trigger_id == trigger_id else t
                for t in q.triggers
            )
            q = TriggerQueue(updated)
        result = self.declare(q, "n1")
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)


    def test_501_2a_excludes_source_that_entered_trigger_zone_during_this_step(self):
        candidates = (
            TurnStartTriggerCandidate(trigger("eligible", "active"), False),
            TurnStartTriggerCandidate(trigger("entered-now", "active"), True),
        )
        result = collect_eligible_turn_start_triggers(candidates, detection_complete=True)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(tuple(t.trigger_id for t in result.queue.triggers), ("eligible",))

    def test_501_2a_returns_empty_queue_when_every_candidate_entered_during_step(self):
        candidates = (TurnStartTriggerCandidate(trigger("late", "active"), True),)
        result = collect_eligible_turn_start_triggers(candidates, detection_complete=True)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.queue, TriggerQueue())

    def test_501_2a_unknown_zone_entry_timing_fails_closed(self):
        candidates = (TurnStartTriggerCandidate(trigger("unknown", "active"), None),)
        result = collect_eligible_turn_start_triggers(candidates, detection_complete=True)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.queue, TriggerQueue())

    def test_501_2a_incomplete_detection_fails_closed(self):
        candidates = (TurnStartTriggerCandidate(trigger("a", "active"), False),)
        result = collect_eligible_turn_start_triggers(candidates, detection_complete=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.queue, TriggerQueue())

    def test_501_2a_duplicate_candidate_ids_fail_closed(self):
        candidates = (
            TurnStartTriggerCandidate(trigger("same", "active"), False),
            TurnStartTriggerCandidate(trigger("same", "nonactive"), False),
        )
        result = collect_eligible_turn_start_triggers(candidates, detection_complete=True)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.queue, TriggerQueue())


    def test_icon_ability_snapshot_survives_turn_start_declaration(self):
        icon = IconAbilitySnapshot("icon-1", "icon-source", "カードを1枚引く。")
        pending = PendingTrigger(
            "with-icon", "active", "source-with-icon", "501.2",
            icon_ability_snapshots=(icon,),
        )
        queue = TriggerQueue().add(pending)
        result = self.declare(queue, "with-icon")
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        declared = result.queue.triggers[0]
        self.assertEqual(declared.status, TriggerStatus.DECLARED)
        self.assertEqual(declared.icon_ability_snapshots, (icon,))

    def test_turn_start_collection_retains_icon_snapshot(self):
        icon = IconAbilitySnapshot("icon-1", "icon-source", "カードを1枚引く。")
        pending = PendingTrigger(
            "with-icon", "active", "source-with-icon", "501.2",
            icon_ability_snapshots=(icon,),
        )
        result = collect_eligible_turn_start_triggers(
            (TurnStartTriggerCandidate(pending, False),),
            detection_complete=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.queue.triggers[0].icon_ability_snapshots, (icon,))

    def test_turn_start_status_transition_preserves_icon_snapshot(self):
        icon = IconAbilitySnapshot("icon-1", "icon-source", "カードを1枚引く。")
        pending = PendingTrigger(
            "with-icon", "active", "source-with-icon", "501.2",
            icon_ability_snapshots=(icon,),
        )
        queue = TriggerQueue().add(pending)
        declared = self.declare(queue, "with-icon")
        self.assertEqual(declared.decision.status, DecisionStatus.LEGAL)
        resolved = tuple(
            t.with_status(TriggerStatus.RESOLVED) if t.trigger_id == "with-icon" else t
            for t in declared.queue.triggers
        )
        self.assertEqual(resolved[0].icon_ability_snapshots, (icon,))

    def test_invalid_player_identity_stops(self):
        result = declare_turn_start_trigger(
            self.queue, "a1", turn_player_id="active", non_turn_player_id="active")
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.queue, self.queue)


if __name__ == "__main__":
    unittest.main()

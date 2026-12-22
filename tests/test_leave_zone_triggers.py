import unittest

from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.triggers import TriggerQueue
from duelmasters_ai.rules.leave_zone_triggers import (
    ElementDepartureEvent,
    evaluate_other_element_left_battle_zone_trigger,
)


class LeaveZoneTriggerTests(unittest.TestCase):
    def evaluate(self, *, source_zone="battle", turn_player="p1",
                 leaving_id="other", from_zone="battle", verified=True,
                 complete=True, queue=None):
        return evaluate_other_element_left_battle_zone_trigger(
            queue=queue or TriggerQueue(),
            trigger_id="wild-galawald-trigger",
            controller_id="p1",
            source_card_id="wild-galawald",
            source_zone_at_event=source_zone,
            turn_player_id=turn_player,
            battle_zone_id="battle",
            event=ElementDepartureEvent(
                "event-1", leaving_id, from_zone, verified,
            ),
            event_detection_complete=complete,
        )

    def test_other_element_leaving_during_controller_turn_queues_trigger(self):
        result = self.evaluate()
        self.assertTrue(result.triggered)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(len(result.queue.triggers), 1)
        self.assertEqual(result.queue.triggers[0].source_card_id, "wild-galawald")

    def test_trigger_does_not_depend_on_source_tapped_state(self):
        # The trigger evaluator has no tapped-state input by design.
        result = self.evaluate()
        self.assertTrue(result.triggered)

    def test_source_leaving_itself_does_not_count_as_another_element(self):
        result = self.evaluate(leaving_id="wild-galawald")
        self.assertFalse(result.triggered)
        self.assertEqual(result.queue.triggers, ())

    def test_event_outside_battle_zone_does_not_match(self):
        result = self.evaluate(from_zone="hand")
        self.assertFalse(result.triggered)

    def test_source_must_be_in_battle_zone_at_event(self):
        result = self.evaluate(source_zone="graveyard")
        self.assertFalse(result.triggered)

    def test_only_controller_turn_matches(self):
        result = self.evaluate(turn_player="p2")
        self.assertFalse(result.triggered)

    def test_unverified_or_incomplete_event_detection_fails_closed(self):
        for kwargs in ({"verified": False}, {"complete": False}):
            with self.subTest(kwargs=kwargs):
                result = self.evaluate(**kwargs)
                self.assertFalse(result.triggered)
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_duplicate_trigger_id_fails_closed_without_mutating_queue(self):
        queue = TriggerQueue().add(__import__(
            "duelmasters_ai.rules.triggers", fromlist=["PendingTrigger"]
        ).PendingTrigger("wild-galawald-trigger", "p1", "wild-galawald", "test"))
        result = self.evaluate(queue=queue)
        self.assertFalse(result.triggered)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(len(result.queue.triggers), 1)


if __name__ == "__main__":
    unittest.main()

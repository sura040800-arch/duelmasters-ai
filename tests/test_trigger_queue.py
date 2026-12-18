import unittest

from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.triggers import PendingTrigger, TriggerQueue, TriggerStatus


class TriggerQueueTests(unittest.TestCase):
    def setUp(self):
        self.first = PendingTrigger("t1", "p1", "card-a", "501.2")
        self.second = PendingTrigger("t2", "p1", "card-b", "501.2")
        self.queue = TriggerQueue().add(self.first).add(self.second)

    def test_triggers_wait_until_explicitly_declared(self):
        self.assertTrue(self.queue.has_pending_or_declared)
        self.assertEqual(self.queue.triggers[0].status, TriggerStatus.PENDING)

    def test_turn_player_can_choose_pending_trigger(self):
        queue, result = self.queue.declare("t2", declaring_player_id="p1")
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(queue.triggers[1].status, TriggerStatus.DECLARED)
        self.assertEqual(queue.triggers[0].status, TriggerStatus.PENDING)

    def test_wrong_player_cannot_declare(self):
        queue, result = self.queue.declare("t1", declaring_player_id="p2")
        self.assertEqual(result.status, DecisionStatus.ILLEGAL)
        self.assertEqual(queue, self.queue)

    def test_cannot_resolve_before_declaration(self):
        queue, result = self.queue.mark_resolved("t1")
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertEqual(queue, self.queue)

    def test_resolve_only_after_declaration(self):
        queue, _ = self.queue.declare("t1", declaring_player_id="p1")
        queue, result = queue.mark_resolved("t1")
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(queue.triggers[0].status, TriggerStatus.RESOLVED)
        self.assertTrue(queue.has_pending_or_declared)

    def test_duplicate_ids_are_rejected(self):
        with self.assertRaises(ValueError):
            self.queue.add(self.first)


if __name__ == "__main__":
    unittest.main()

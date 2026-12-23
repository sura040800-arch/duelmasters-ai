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

    def test_turn_player_triggers_are_offered_before_non_turn_player(self):
        queue = self.queue.add(PendingTrigger("t3", "p2", "card-c", "603.3"))
        ids, result = queue.declaration_candidates(
            turn_player_id="p1", non_turn_player_id="p2"
        )
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(ids, ("t1", "t2"))

    def test_non_turn_player_waits_until_turn_player_triggers_resolve(self):
        queue = self.queue.add(PendingTrigger("t3", "p2", "card-c", "603.3"))
        for trigger_id in ("t1", "t2"):
            queue, result = queue.declare_in_turn_player_order(
                trigger_id, declaring_player_id="p1",
                turn_player_id="p1", non_turn_player_id="p2",
            )
            self.assertEqual(result.status, DecisionStatus.LEGAL)
            queue, result = queue.mark_resolved(trigger_id)
            self.assertEqual(result.status, DecisionStatus.LEGAL)
        ids, result = queue.declaration_candidates(
            turn_player_id="p1", non_turn_player_id="p2"
        )
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(ids, ("t3",))

    def test_non_turn_player_cannot_declare_while_turn_player_has_pending(self):
        queue = self.queue.add(PendingTrigger("t3", "p2", "card-c", "603.3"))
        updated, result = queue.declare_in_turn_player_order(
            "t3", declaring_player_id="p2",
            turn_player_id="p1", non_turn_player_id="p2",
        )
        self.assertEqual(result.status, DecisionStatus.ILLEGAL)
        self.assertEqual(updated, queue)

    def test_no_next_declaration_while_another_trigger_is_declared(self):
        queue, _ = self.queue.declare("t1", declaring_player_id="p1")
        ids, result = queue.declaration_candidates(
            turn_player_id="p1", non_turn_player_id="p2"
        )
        self.assertEqual(ids, ())
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)

    def test_unknown_controller_fails_closed(self):
        queue = self.queue.add(PendingTrigger("t3", "p3", "card-c", "603.3"))
        ids, result = queue.declaration_candidates(
            turn_player_id="p1", non_turn_player_id="p2"
        )
        self.assertEqual(ids, ())
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)

    def test_status_transition_preserves_trigger_time_icon_snapshot(self):
        from duelmasters_ai.rules.triggers import IconAbilitySnapshot

        icon = IconAbilitySnapshot("icon-1", "icon-source", "カードを1枚引く。")
        pending = PendingTrigger(
            "with-icon", "p1", "source", "603.3",
            icon_ability_snapshots=(icon,),
        )
        declared = pending.with_status(TriggerStatus.DECLARED)
        resolved = declared.with_status(TriggerStatus.RESOLVED)
        self.assertEqual(declared.icon_ability_snapshots, (icon,))
        self.assertEqual(resolved.icon_ability_snapshots, (icon,))
        self.assertEqual(resolved.status, TriggerStatus.RESOLVED)

    def test_invalid_status_transition_is_rejected(self):
        with self.assertRaises(ValueError):
            self.first.with_status("resolved")

    def test_malformed_trigger_identity_fails_with_value_error(self):
        with self.assertRaises(ValueError):
            PendingTrigger(None, "p1", "card", "603.3")

    def test_same_icon_id_from_different_source_cards_is_preserved(self):
        from duelmasters_ai.rules.triggers import IconAbilitySnapshot

        first = IconAbilitySnapshot("icon-1", "source-a", "カードを1枚引く。")
        second = IconAbilitySnapshot("icon-1", "source-b", "カードを1枚捨てる。")
        pending = PendingTrigger(
            "with-two-sources", "p1", "trigger-source", "603.3",
            icon_ability_snapshots=(first, second),
        )
        self.assertEqual(pending.icon_ability_snapshots, (first, second))

    def test_duplicate_icon_id_from_same_source_is_rejected(self):
        from duelmasters_ai.rules.triggers import IconAbilitySnapshot

        first = IconAbilitySnapshot("icon-1", "source-a", "カードを1枚引く。")
        duplicate = IconAbilitySnapshot("icon-1", "source-a", "カードを1枚捨てる。")
        with self.assertRaises(ValueError):
            PendingTrigger(
                "duplicate-icon", "p1", "trigger-source", "603.3",
                icon_ability_snapshots=(first, duplicate),
            )

    def test_queue_rejects_non_tuple_or_non_trigger_entries(self):
        with self.assertRaises(ValueError):
            TriggerQueue([self.first])
        with self.assertRaises(ValueError):
            TriggerQueue((self.first, None))

    def test_queue_rejects_duplicate_ids_on_direct_construction(self):
        with self.assertRaises(ValueError):
            TriggerQueue((self.first, self.first))

    def test_add_rejects_non_trigger_values(self):
        with self.assertRaises(ValueError):
            self.queue.add(None)

    def test_duplicate_ids_are_rejected(self):
        with self.assertRaises(ValueError):
            self.queue.add(self.first)


if __name__ == "__main__":
    unittest.main()

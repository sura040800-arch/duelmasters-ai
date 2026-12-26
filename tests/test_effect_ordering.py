import unittest

from duelmasters_ai.rules.effect_ordering import EffectClass, EffectQueue
from duelmasters_ai.rules.status import DecisionStatus


class EffectOrderingTests(unittest.TestCase):
    def setUp(self):
        self.queue = EffectQueue("active", "nonactive")

    def add(self, queue, effect_id, controller, kind=EffectClass.OTHER):
        decision, queue = queue.add(effect_id, controller, kind)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        return queue

    def candidates(self, queue):
        decision, ids, _ = queue.next_effect()
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        return ids

    def test_shield_trigger_effects_precede_other_effects(self):
        q = self.add(self.queue, "ordinary-active", "active")
        q = self.add(q, "s-trigger-nonactive", "nonactive", EffectClass.S_TRIGGER)
        self.assertEqual(self.candidates(q), ("s-trigger-nonactive",))

    def test_turn_player_special_effects_before_non_turn_player_special(self):
        decision, q = self.queue.add_batch((
            ("s1", "nonactive", EffectClass.S_TRIGGER),
            ("s2", "active", EffectClass.S_BACK),
        ))
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(self.candidates(q), ("s2",))

    def test_simultaneous_shield_effects_share_one_batch_and_turn_player_goes_first(self):
        decision, q = self.queue.add_batch((
            ("nonturn-trigger", "nonactive", EffectClass.S_TRIGGER),
            ("turn-trigger-a", "active", EffectClass.S_TRIGGER),
            ("turn-trigger-b", "active", EffectClass.S_BACK),
        ))
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(
            {item.arrival_order for item in q.pending},
            {self.queue.next_arrival_order},
        )
        self.assertEqual(
            set(self.candidates(q)), {"turn-trigger-a", "turn-trigger-b"}
        )
        _, q = q.declare("turn-trigger-a")
        _, q = q.finish("turn-trigger-a", resolution_confirmed=True)
        self.assertEqual(self.candidates(q), ("turn-trigger-b",))
        _, q = q.declare("turn-trigger-b")
        _, q = q.finish("turn-trigger-b", resolution_confirmed=True)
        self.assertEqual(self.candidates(q), ("nonturn-trigger",))

    def test_new_simultaneous_shield_batch_preempts_old_batch_as_a_group(self):
        decision, q = self.queue.add_batch((
            ("old-turn", "active", EffectClass.S_TRIGGER),
            ("old-nonturn", "nonactive", EffectClass.S_TRIGGER),
        ))
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        _, q = q.declare("old-turn")
        decision, q = q.add_batch((
            ("new-nonturn", "nonactive", EffectClass.G_STRIKE),
            ("new-turn", "active", EffectClass.S_BACK),
        ), triggered_during_special_resolution=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        _, q = q.finish("old-turn", resolution_confirmed=True)
        self.assertEqual(self.candidates(q), ("new-turn",))
        _, q = q.declare("new-turn")
        _, q = q.finish("new-turn", resolution_confirmed=True)
        self.assertEqual(self.candidates(q), ("new-nonturn",))


    def test_new_special_effect_during_ordinary_resolution_does_not_claim_101_4g(self):
        q = self.add(self.queue, "ordinary", "active", EffectClass.OTHER)
        _, q = q.declare("ordinary")
        decision, unchanged = q.add(
            "new-shield", "active", EffectClass.S_TRIGGER,
            triggered_during_special_resolution=True,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, q)

    def test_new_special_batch_without_101_4g_does_not_preempt_older_special_batch(self):
        q = self.add(self.queue, "old", "active", EffectClass.S_TRIGGER)
        _, q = q.declare("old")
        # The old effect has finished; this later event is not 101.4g.
        _, q = q.finish("old", resolution_confirmed=True)
        q = self.add(q, "older-waiting", "nonactive", EffectClass.G_STRIKE)
        q = self.add(q, "later", "active", EffectClass.S_BACK)
        self.assertEqual(self.candidates(q), ("older-waiting",))

    def test_invalid_batch_is_atomic(self):
        original = self.queue
        decision, updated = original.add_batch((
            ("valid", "active", EffectClass.S_TRIGGER),
            ("invalid", "third-player", EffectClass.OTHER),
        ))
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(updated, original)

    def test_turn_player_chooses_among_own_ordinary_effects(self):
        q = self.add(self.queue, "a1", "active")
        q = self.add(q, "a2", "active")
        q = self.add(q, "n1", "nonactive")
        self.assertEqual(set(self.candidates(q)), {"a1", "a2"})

    def test_non_turn_player_waits_until_active_player_effects_finish(self):
        q = self.add(self.queue, "a1", "active")
        q = self.add(q, "n1", "nonactive")
        self.assertEqual(self.candidates(q), ("a1",))
        _, q = q.declare("a1")
        _, q = q.finish("a1", resolution_confirmed=True)
        self.assertEqual(self.candidates(q), ("n1",))

    def test_new_shield_trigger_preempts_older_waiting_shield_trigger(self):
        q = self.add(self.queue, "old", "active", EffectClass.S_TRIGGER)
        _, q = q.declare("old")
        decision, q = q.add("new", "nonactive", EffectClass.G_STRIKE,
                            triggered_during_special_resolution=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        _, q = q.finish("old", resolution_confirmed=True)
        self.assertEqual(self.candidates(q), ("new",))

    def test_current_effect_must_finish_before_new_effect_is_declared(self):
        q = self.add(self.queue, "a1", "active")
        _, q = q.declare("a1")
        decision, ids, _ = q.next_effect()
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(ids)

    def test_unconfirmed_effect_does_not_leave_resolving_state(self):
        q = self.add(self.queue, "a1", "active")
        _, q = q.declare("a1")
        decision, unchanged = q.finish("a1", resolution_confirmed=False)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, q)

    def test_invalid_controller_is_not_queued(self):
        decision, q = self.queue.add("x", "third", EffectClass.OTHER)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(q, self.queue)


if __name__ == "__main__":
    unittest.main()

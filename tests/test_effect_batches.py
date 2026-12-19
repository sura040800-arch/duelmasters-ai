import unittest
from duelmasters_ai.rules import DecisionStatus, EffectBatchQueue, EffectClass

class EffectBatchTests(unittest.TestCase):
    def setUp(self):
        self.q = EffectBatchQueue("active", "nonactive")

    def add(self, q, effect_id, controller, kind, batch, **kwargs):
        decision, updated = q.add(effect_id, controller, kind, batch, **kwargs)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        return updated

    def test_all_effects_in_same_batch_are_offered_to_turn_player_first(self):
        q = self.add(self.q, "a", "active", EffectClass.S_TRIGGER, "same")
        q = self.add(q, "n", "nonactive", EffectClass.S_TRIGGER, "same")
        self.assertEqual(q.choices()[1], ("a",))

    def test_same_controller_can_choose_any_effect_in_batch(self):
        q = self.add(self.q, "a1", "active", EffectClass.S_TRIGGER, "same")
        q = self.add(q, "a2", "active", EffectClass.S_BACK, "same")
        self.assertEqual(set(q.choices()[1]), {"a1", "a2"})

    def test_new_special_batch_during_special_resolution_preempts_older_batch(self):
        q = self.add(self.q, "resolving", "active", EffectClass.S_TRIGGER, "current")
        q = self.add(q, "older-waiting", "nonactive", EffectClass.S_TRIGGER, "older")
        _, q = q.declare("resolving")
        q = self.add(q, "new-active", "active", EffectClass.G_STRIKE, "new", triggered_during_special_resolution=True)
        q = self.add(q, "new-nonactive", "nonactive", EffectClass.S_BACK, "new", triggered_during_special_resolution=True)
        _, q = q.finish("resolving", confirmed=True)
        self.assertEqual(q.choices()[1], ("new-active",))

    def test_turn_player_effect_waiting_during_non_turn_resolution_takes_priority_afterward(self):
        q = self.add(self.q, "nonactive-current", "nonactive", EffectClass.OTHER, "current")
        _, q = q.declare("nonactive-current")
        q = self.add(q, "active-triggered", "active", EffectClass.OTHER, "new-active")
        q = self.add(q, "nonactive-waiting", "nonactive", EffectClass.OTHER, "old-nonactive")
        decision, unchanged = q.choices()
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, ())
        _, q = q.finish("nonactive-current", confirmed=True)
        self.assertEqual(q.choices()[1], ("active-triggered",))
    def test_non_special_new_event_does_not_claim_101_4g_priority(self):
        q = self.add(self.q, "old", "active", EffectClass.S_TRIGGER, "old")
        _, q = q.declare("old")
        decision, unchanged = q.add("bad", "active", EffectClass.OTHER, "new", triggered_during_special_resolution=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, q)

    def test_101_4g_cannot_be_claimed_during_an_ordinary_effect(self):
        q = self.add(self.q, "ordinary", "active", EffectClass.OTHER, "ordinary")
        _, q = q.declare("ordinary")
        decision, unchanged = q.add("new-trigger", "active", EffectClass.S_TRIGGER, "new", triggered_during_special_resolution=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, q)
    def test_effects_wait_until_current_effect_finishes(self):
        q = self.add(self.q, "one", "active", EffectClass.OTHER, "b1")
        _, q = q.declare("one")
        q = self.add(q, "two", "active", EffectClass.OTHER, "b2")
        self.assertEqual(q.choices()[0].status, DecisionStatus.UNKNOWN)
        _, q = q.finish("one", confirmed=True)
        self.assertEqual(q.choices()[1], ("two",))

if __name__ == "__main__":
    unittest.main()
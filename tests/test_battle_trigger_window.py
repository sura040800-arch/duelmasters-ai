import unittest

from duelmasters_ai.rules.battle_trigger_window import BattleTriggerWindow
from duelmasters_ai.rules.effect_ordering import EffectClass, PendingEffect
from duelmasters_ai.rules.status import DecisionStatus


class BattleTriggerWindowTests(unittest.TestCase):
    def setUp(self):
        self.window = BattleTriggerWindow.create("active", "nonactive")

    def trigger(self, trigger_id, controller):
        return PendingEffect(trigger_id, controller, EffectClass.OTHER, 0)

    def test_turn_player_effects_are_offered_first(self):
        decision, window = self.window.collect_initial(
            (self.trigger("n1", "nonactive"), self.trigger("a1", "active")),
            detection_complete=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        decision, candidates, _ = window.next_candidates()
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(candidates, ("a1",))

    def test_turn_player_can_choose_order_among_own_triggers(self):
        _, window = self.window.collect_initial(
            (self.trigger("a1", "active"), self.trigger("a2", "active"),
             self.trigger("n1", "nonactive")),
            detection_complete=True,
        )
        decision, candidates, _ = window.next_candidates()
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(set(candidates), {"a1", "a2"})

    def test_new_trigger_waits_for_current_effect_then_active_player_priority_applies(self):
        _, window = self.window.collect_initial(
            (self.trigger("n1", "nonactive"),),
            detection_complete=True,
        )
        _, window = window.declare("n1")
        decision, window = window.finish(
            "n1", resolution_confirmed=True,
            newly_triggered=(self.trigger("a1-generated", "active"),),
            new_trigger_detection_complete=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        decision, candidates, _ = window.next_candidates()
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(candidates, ("a1-generated",))

    def test_incomplete_detection_fails_closed(self):
        decision, unchanged = self.window.collect_initial(
            (self.trigger("a1", "active"),), detection_complete=False,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, self.window)

    def test_unverified_new_triggers_do_not_finish_current_effect(self):
        _, window = self.window.collect_initial(
            (self.trigger("a1", "active"),), detection_complete=True,
        )
        _, window = window.declare("a1")
        decision, unchanged = window.finish(
            "a1", resolution_confirmed=True, newly_triggered=(),
            new_trigger_detection_complete=False,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, window)

    def test_duplicate_trigger_identity_is_rejected(self):
        _, window = self.window.collect_initial(
            (self.trigger("a1", "active"),), detection_complete=True,
        )
        _, window = window.declare("a1")
        decision, unchanged = window.finish(
            "a1", resolution_confirmed=True,
            newly_triggered=(self.trigger("a1", "active"),),
            new_trigger_detection_complete=True,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, window)

    def test_shield_trigger_class_is_not_accepted_in_battle_window(self):
        decision, unchanged = self.window.collect_initial(
            (PendingEffect("s1", "active", EffectClass.S_TRIGGER, 0),),
            detection_complete=True,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, self.window)

    def test_window_completes_only_after_all_triggers_resolve(self):
        _, window = self.window.collect_initial(
            (self.trigger("a1", "active"),), detection_complete=True,
        )
        self.assertEqual(window.complete().status, DecisionStatus.UNKNOWN)
        _, window = window.declare("a1")
        _, window = window.finish(
            "a1", resolution_confirmed=True, newly_triggered=(),
            new_trigger_detection_complete=True,
        )
        self.assertEqual(window.complete().status, DecisionStatus.LEGAL)


if __name__ == "__main__":
    unittest.main()

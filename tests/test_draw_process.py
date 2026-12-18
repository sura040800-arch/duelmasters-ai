import unittest

from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.draw_process import DrawPhase, DrawProcess


class DrawProcessTests(unittest.TestCase):
    def test_normal_draw_resolves_triggers_before_hand_move(self):
        process = DrawProcess("p1")
        decision, process = process.process_replacement(
            effects_checked=True, replacement_applied=False,
            replacement_result_draws_card=False, deck_has_card=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(process.phase, DrawPhase.DRAW_TRIGGER_RESOLUTION)
        decision, process = process.finish_draw_triggers(all_triggers_resolved=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(process.phase, DrawPhase.ADD_TO_HAND)
        decision, process = process.finish_add_to_hand(card_moved_to_hand=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(process.phase, DrawPhase.COMPLETE)

    def test_empty_deck_attempt_does_not_trigger_draw_abilities(self):
        process = DrawProcess("p1")
        decision, process = process.process_replacement(
            effects_checked=True, replacement_applied=False,
            replacement_result_draws_card=False, deck_has_card=False,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(process.phase, DrawPhase.COMPLETE)
        self.assertFalse(process.card_actually_drawn)
        self.assertFalse(process.draw_triggers_pending)

    def test_empty_deck_still_checks_replacement(self):
        process = DrawProcess("p1")
        decision, unchanged = process.process_replacement(
            effects_checked=False, replacement_applied=False,
            replacement_result_draws_card=False, deck_has_card=False,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, process)

    def test_replacement_can_supply_card_even_if_deck_empty(self):
        process = DrawProcess("p1")
        decision, process = process.process_replacement(
            effects_checked=True, replacement_applied=True,
            replacement_result_draws_card=True, deck_has_card=False,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(process, DrawProcess("p1"))

    def test_cannot_skip_pending_draw_triggers(self):
        process = DrawProcess("p1")
        _, process = process.process_replacement(
            effects_checked=True, replacement_applied=False,
            replacement_result_draws_card=False, deck_has_card=True,
        )
        decision, unchanged = process.finish_draw_triggers(all_triggers_resolved=False)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, process)

    def test_cannot_move_to_hand_before_triggers(self):
        decision, unchanged = DrawProcess("p1").finish_add_to_hand(card_moved_to_hand=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, DrawProcess("p1"))


if __name__ == "__main__":
    unittest.main()

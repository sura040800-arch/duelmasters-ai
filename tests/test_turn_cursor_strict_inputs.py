import unittest

from duelmasters_ai.game.turn import TurnCursor, TurnStep
from duelmasters_ai.rules import DecisionStatus


class TurnCursorStrictInputTests(unittest.TestCase):
    def test_non_boolean_pending_effect_acknowledgement_fails_closed(self):
        cursor = TurnCursor(1, "p1", TurnStep.MAIN)
        for value in (1, "yes", None):
            with self.subTest(value=value):
                next_cursor, decision = cursor.advance(
                    no_pending_effects=value,
                    turn_player_has_no_more_actions=True,
                )
                self.assertIsNone(next_cursor)
                self.assertIs(decision.status, DecisionStatus.UNKNOWN)

    def test_non_boolean_action_acknowledgement_fails_closed(self):
        cursor = TurnCursor(1, "p1", TurnStep.MAIN)
        for value in (1, "yes", None):
            with self.subTest(value=value):
                next_cursor, decision = cursor.advance(
                    no_pending_effects=True,
                    turn_player_has_no_more_actions=value,
                )
                self.assertIsNone(next_cursor)
                self.assertIs(decision.status, DecisionStatus.UNKNOWN)

    def test_non_boolean_extra_turn_flag_fails_closed(self):
        cursor = TurnCursor(1, "p1", TurnStep.TURN_END)
        for value in (1, "yes", None):
            with self.subTest(value=value):
                next_cursor, decision = cursor.advance(
                    no_pending_effects=True,
                    turn_player_has_no_more_actions=True,
                    extra_turn_granted=value,
                    next_active_player_id="p2",
                )
                self.assertIsNone(next_cursor)
                self.assertIs(decision.status, DecisionStatus.UNKNOWN)

    def test_non_string_next_player_fails_closed(self):
        cursor = TurnCursor(1, "p1", TurnStep.TURN_END)
        next_cursor, decision = cursor.advance(
            no_pending_effects=True,
            turn_player_has_no_more_actions=True,
            next_active_player_id=2,
        )
        self.assertIsNone(next_cursor)
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)

    def test_valid_step_advance_remains_available_as_local_sequence(self):
        cursor = TurnCursor(1, "p1", TurnStep.MAIN)
        next_cursor, decision = cursor.advance(
            no_pending_effects=True,
            turn_player_has_no_more_actions=True,
        )
        self.assertIs(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(next_cursor.step, TurnStep.ATTACK)
        self.assertEqual(next_cursor.turn_number, 1)
        self.assertEqual(next_cursor.active_player_id, "p1")

    def test_constructor_rejects_bool_and_non_integer_turn_numbers(self):
        for value in (True, False, "1", 1.0, None):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    TurnCursor(value, "p1", TurnStep.TURN_START)

    def test_constructor_rejects_non_string_or_blank_player_ids(self):
        for value in (None, 1, "", "   "):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    TurnCursor(1, value, TurnStep.TURN_START)

    def test_constructor_rejects_untyped_steps(self):
        with self.assertRaises(ValueError):
            TurnCursor(1, "p1", "main")


if __name__ == "__main__":
    unittest.main()

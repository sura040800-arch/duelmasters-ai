import unittest

from duelmasters_ai.game.turn import TURN_STEP_ORDER, TurnCursor, TurnStep
from duelmasters_ai.rules import DecisionStatus


class TurnSequenceTests(unittest.TestCase):
    def test_official_six_step_order_is_preserved(self):
        self.assertEqual(
            TURN_STEP_ORDER,
            (
                TurnStep.TURN_START,
                TurnStep.DRAW,
                TurnStep.MANA_CHARGE,
                TurnStep.MAIN,
                TurnStep.ATTACK,
                TurnStep.TURN_END,
            ),
        )

    def test_cannot_advance_while_effects_are_pending(self):
        cursor = TurnCursor(1, "p1", TurnStep.TURN_START)
        next_cursor, result = cursor.advance(
            no_pending_effects=False,
            turn_player_has_no_more_actions=True,
        )
        self.assertIsNone(next_cursor)
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertFalse(result.may_execute)

    def test_cannot_advance_while_turn_player_can_act(self):
        cursor = TurnCursor(1, "p1", TurnStep.MAIN)
        next_cursor, result = cursor.advance(
            no_pending_effects=True,
            turn_player_has_no_more_actions=False,
        )
        self.assertIsNone(next_cursor)
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)

    def test_advances_to_next_step_only_when_both_conditions_are_confirmed(self):
        cursor = TurnCursor(1, "p1", TurnStep.DRAW)
        next_cursor, result = cursor.advance(
            no_pending_effects=True,
            turn_player_has_no_more_actions=True,
        )
        self.assertEqual(next_cursor.step, TurnStep.MANA_CHARGE)
        self.assertEqual(next_cursor.turn_number, 1)
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(result.rule_reference, "総合ゲームルール Ver.1.54 500.1-500.2")

    def test_end_of_turn_wraps_to_next_turn_start(self):
        cursor = TurnCursor(4, "p2", TurnStep.TURN_END)
        next_cursor, result = cursor.advance(
            no_pending_effects=True,
            turn_player_has_no_more_actions=True,
            next_active_player_id="p1",
        )
        self.assertEqual(next_cursor.turn_number, 5)
        self.assertEqual(next_cursor.step, TurnStep.TURN_START)
        self.assertEqual(next_cursor.active_player_id, "p1")
        self.assertEqual(result.status, DecisionStatus.LEGAL)

    def test_end_of_turn_requires_next_player(self):
        cursor = TurnCursor(4, "p2", TurnStep.TURN_END)
        next_cursor, result = cursor.advance(no_pending_effects=True, turn_player_has_no_more_actions=True)
        self.assertIsNone(next_cursor)
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)

    def test_normal_turn_cannot_pass_to_same_player(self):
        cursor = TurnCursor(4, "p2", TurnStep.TURN_END)
        next_cursor, result = cursor.advance(no_pending_effects=True, turn_player_has_no_more_actions=True, next_active_player_id="p2")
        self.assertIsNone(next_cursor)
        self.assertEqual(result.status, DecisionStatus.ILLEGAL)

    def test_extra_turn_keeps_same_player(self):
        cursor = TurnCursor(4, "p2", TurnStep.TURN_END)
        next_cursor, result = cursor.advance(no_pending_effects=True, turn_player_has_no_more_actions=True, extra_turn_granted=True)
        self.assertEqual(next_cursor.active_player_id, "p2")
        self.assertEqual(next_cursor.turn_number, 5)
        self.assertEqual(result.status, DecisionStatus.LEGAL)
    def test_invalid_turn_number_is_rejected(self):
        with self.assertRaises(ValueError):
            TurnCursor(0, "p1")


if __name__ == "__main__":
    unittest.main()

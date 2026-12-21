import unittest

from duelmasters_ai.game.state import (
    AuraAttachment, CardInstance, GameState, PlayerState, ZoneState,
)
from duelmasters_ai.game.turn import TurnCursor, TurnStep
from duelmasters_ai.rules.turn_advance import advance_integrated_turn
from duelmasters_ai.rules.status import DecisionStatus


class IntegratedTurnAdvanceTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")), (), "p1",
        )
        self.cursor = TurnCursor(1, "p1", TurnStep.TURN_END)

    def test_normal_turn_handoff_updates_cursor_and_game_state_atomically(self):
        result = advance_integrated_turn(
            self.state, self.cursor, no_pending_effects=True,
            turn_player_has_no_more_actions=True, next_active_player_id="p2", pending_cards_cleared=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.cursor.active_player_id, "p2")
        self.assertEqual(result.game_state.active_player_id, "p2")
        self.assertEqual(result.cursor.turn_number, 2)
        self.assertEqual(result.game_state.revision, 1)

    def test_extra_turn_keeps_same_player_in_both(self):
        result = advance_integrated_turn(
            self.state, self.cursor, no_pending_effects=True,
            turn_player_has_no_more_actions=True, extra_turn_granted=True, pending_cards_cleared=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.cursor.active_player_id, "p1")
        self.assertEqual(result.game_state.active_player_id, "p1")

    def test_unknown_next_player_does_not_mutate(self):
        result = advance_integrated_turn(
            self.state, self.cursor, no_pending_effects=True,
            turn_player_has_no_more_actions=True, next_active_player_id="p3", pending_cards_cleared=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)
        self.assertEqual(result.cursor, self.cursor)

    def test_cursor_state_mismatch_does_not_mutate(self):
        wrong = TurnCursor(1, "p2", TurnStep.TURN_END)
        result = advance_integrated_turn(
            self.state, wrong, no_pending_effects=True,
            turn_player_has_no_more_actions=True, next_active_player_id="p2",
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)
        self.assertEqual(result.cursor, wrong)

    def test_turn_end_requires_pending_card_cleanup_confirmation(self):
        result = advance_integrated_turn(
            self.state, self.cursor, no_pending_effects=True,
            turn_player_has_no_more_actions=True, next_active_player_id="p2",
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_three_player_state_is_rejected(self):
        state = GameState(
            (PlayerState("p1"), PlayerState("p2"), PlayerState("p3")), (), "p1",
        )
        result = advance_integrated_turn(
            state, self.cursor, no_pending_effects=True,
            turn_player_has_no_more_actions=True, next_active_player_id="p2",
            pending_cards_cleared=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_turn_handoff_preserves_card_composition_and_attachment_state(self):
        cards = (
            CardInstance("aura", "aura-def", "p1"),
            CardInstance("host", "creature-def", "p1"),
        )
        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (ZoneState("battle", cards, "p1"),),
            "p1",
            aura_attachments=(AuraAttachment("aura", "host", 0),),
        )
        cursor = TurnCursor(1, "p1", TurnStep.TURN_END)
        result = advance_integrated_turn(
            state, cursor, no_pending_effects=True,
            turn_player_has_no_more_actions=True, next_active_player_id="p2",
            pending_cards_cleared=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.zones, state.zones)
        self.assertEqual(result.game_state.aura_attachments, state.aura_attachments)
        self.assertEqual(result.game_state.compositions, state.compositions)
        self.assertEqual(result.game_state.crossgear_attachments, state.crossgear_attachments)
        self.assertEqual(result.game_state.castle_fortifications, state.castle_fortifications)
        self.assertEqual(result.game_state.weapon_attachments, state.weapon_attachments)

    def test_pending_effects_block_both_updates(self):
        result = advance_integrated_turn(
            self.state, self.cursor, no_pending_effects=False,
            turn_player_has_no_more_actions=True, next_active_player_id="p2",
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)
        self.assertEqual(result.cursor, self.cursor)


    def test_malformed_cursor_is_rejected_without_exception_or_mutation(self):
        result = advance_integrated_turn(
            self.state, None, no_pending_effects=True,
            turn_player_has_no_more_actions=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)
        self.assertIsNone(result.cursor)

    def test_non_boolean_step_confirmation_is_rejected(self):
        result = advance_integrated_turn(
            self.state, self.cursor, no_pending_effects=1,
            turn_player_has_no_more_actions=True, next_active_player_id="p2",
            pending_cards_cleared=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)
        self.assertEqual(result.cursor, self.cursor)

    def test_malformed_next_player_is_rejected_without_exception(self):
        result = advance_integrated_turn(
            self.state, self.cursor, no_pending_effects=True,
            turn_player_has_no_more_actions=True, next_active_player_id=2,
            pending_cards_cleared=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)
        self.assertEqual(result.cursor, self.cursor)

    def test_invalid_revision_is_rejected_without_state_change(self):
        state = GameState(
            self.state.players, self.state.zones, self.state.active_player_id,
            revision=True,
        )
        result = advance_integrated_turn(
            state, self.cursor, no_pending_effects=True,
            turn_player_has_no_more_actions=True, next_active_player_id="p2",
            pending_cards_cleared=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)
        self.assertEqual(result.cursor, self.cursor)


if __name__ == "__main__":
    unittest.main()

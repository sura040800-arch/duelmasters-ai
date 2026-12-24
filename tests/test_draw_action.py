import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState, TurnCursor, TurnStep
from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.draw_action import execute_normal_draw


class NormalDrawActionTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("deck-p1", (
                    CardInstance("top", "def-top", "p1"),
                    CardInstance("next", "def-next", "p1"),
                ), "p1", ZoneKind.DECK),
                ZoneState("hand-p1", (), "p1", ZoneKind.HAND),
            ),
            "p1",
        )
        self.turn = TurnCursor(2, "p1", TurnStep.DRAW)
        self.args = dict(
            player_id="p1", deck_zone_id="deck-p1", hand_zone_id="hand-p1",
            top_card_instance_id="top", is_first_player=False, is_first_turn=False,
            replacement_and_prevention_checked=True,
            draw_triggers_checked_and_resolved=True,
        )

    def test_draws_exact_top_card(self):
        result = execute_normal_draw(self.state, self.turn, **self.args)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.cards_drawn, 1)
        self.assertEqual(result.game_state.zones[0].cards[0].instance_id, "next")
        self.assertEqual(result.game_state.zones[1].cards[0].instance_id, "top")
        self.assertEqual(self.state.zones[0].cards[0].instance_id, "top")

    def test_first_player_first_turn_skips_draw(self):
        args = dict(self.args, is_first_player=True, is_first_turn=True,
                    top_card_instance_id=None)
        result = execute_normal_draw(self.state, self.turn, **args)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.cards_drawn, 0)
        self.assertEqual(result.game_state, self.state)

    def test_wrong_step_is_illegal(self):
        result = execute_normal_draw(self.state, TurnCursor(2, "p1", TurnStep.MAIN), **self.args)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_unchecked_effects_fail_closed(self):
        args = dict(self.args, replacement_and_prevention_checked=False)
        result = execute_normal_draw(self.state, self.turn, **args)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_unresolved_draw_triggers_fail_closed(self):
        args = dict(self.args, draw_triggers_checked_and_resolved=False)
        result = execute_normal_draw(self.state, self.turn, **args)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_wrong_top_card_fails_closed(self):
        args = dict(self.args, top_card_instance_id="next")
        result = execute_normal_draw(self.state, self.turn, **args)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_wrong_zone_kinds_stop_without_mutation(self):
        wrong_kinds = GameState(
            self.state.players,
            (
                ZoneState("deck-p1", self.state.zones[0].cards, "p1", ZoneKind.HAND),
                ZoneState("hand-p1", (), "p1", ZoneKind.DECK),
            ),
            "p1",
        )
        result = execute_normal_draw(wrong_kinds, self.turn, **self.args)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, wrong_kinds)

    def test_unverified_zone_kinds_stop_without_mutation(self):
        unverified = GameState(
            self.state.players,
            (
                ZoneState("deck-p1", self.state.zones[0].cards, "p1"),
                self.state.zones[1],
            ),
            "p1",
        )
        result = execute_normal_draw(unverified, self.turn, **self.args)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, unverified)

    def test_empty_deck_does_not_guess_loss_resolution(self):
        empty = GameState(self.state.players, (
            ZoneState("deck-p1", (), "p1", ZoneKind.DECK), self.state.zones[1]),
            "p1")
        result = execute_normal_draw(empty, self.turn, **dict(self.args, top_card_instance_id=None))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, empty)


if __name__ == "__main__":
    unittest.main()

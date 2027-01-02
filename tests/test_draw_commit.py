import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules.draw_process import DrawPhase, DrawProcess
from duelmasters_ai.rules.draw_commit import commit_processed_draw_to_hand
from duelmasters_ai.rules.status import DecisionStatus


class DrawCommitTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("deck", (
                    CardInstance("top", "d1", "p1"),
                    CardInstance("next", "d2", "p1"),
                ), "p1", kind=ZoneKind.DECK),
                ZoneState("hand", (), "p1", kind=ZoneKind.HAND),
            ), "p1",
        )
        self.ready = DrawProcess(
            "p1", DrawPhase.ADD_TO_HAND, True, False, True,
        )

    def test_moves_only_top_card_after_trigger_resolution(self):
        result = commit_processed_draw_to_hand(
            self.state, self.ready, deck_zone_id="deck",
            hand_zone_id="hand", top_card_instance_id="top",
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, self.state)
        self.assertIs(result.draw_process, self.ready)
        self.assertEqual([c.instance_id for c in self.state.zones[0].cards], ["top", "next"])
        self.assertEqual(self.state.zones[1].cards, ())
        self.assertEqual(self.state.revision, 0)

    def test_cannot_move_before_triggers_finish(self):
        process = DrawProcess("p1", DrawPhase.DRAW_TRIGGER_RESOLUTION, True, True, True)
        result = commit_processed_draw_to_hand(
            self.state, process, deck_zone_id="deck",
            hand_zone_id="hand", top_card_instance_id="top",
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_cannot_select_non_top_card(self):
        result = commit_processed_draw_to_hand(
            self.state, self.ready, deck_zone_id="deck",
            hand_zone_id="hand", top_card_instance_id="next",
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_cannot_draw_from_opponents_deck(self):
        state = GameState(
            self.state.players,
            (ZoneState("deck", self.state.zones[0].cards, "p2", kind=ZoneKind.DECK),
             self.state.zones[1]), "p1",
        )
        result = commit_processed_draw_to_hand(
            state, self.ready, deck_zone_id="deck",
            hand_zone_id="hand", top_card_instance_id="top",
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, state)

    def test_unverified_zone_identity_fails_closed(self):
        state = GameState(
            self.state.players,
            (
                ZoneState("deck", self.state.zones[0].cards, "p1"),
                self.state.zones[1],
            ), "p1",
        )
        result = commit_processed_draw_to_hand(
            state, self.ready, deck_zone_id="deck",
            hand_zone_id="hand", top_card_instance_id="top",
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_cannot_skip_replacement_check(self):
        process = DrawProcess("p1", DrawPhase.ADD_TO_HAND, True, False, False)
        result = commit_processed_draw_to_hand(
            self.state, process, deck_zone_id="deck",
            hand_zone_id="hand", top_card_instance_id="top",
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)


if __name__ == "__main__":
    unittest.main()

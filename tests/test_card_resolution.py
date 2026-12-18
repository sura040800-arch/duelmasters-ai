import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneState
from duelmasters_ai.rules.card_resolution import move_resolved_card
from duelmasters_ai.rules.status import DecisionStatus


class CardResolutionTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("stack", (CardInstance("c1", "def1", "p1"),), "p1"),
                ZoneState("battle", (), None),
                ZoneState("graveyard", (), "p1"),
            ),
            "p1",
        )

    def move(self, **kwargs):
        defaults = dict(
            player_id="p1", card_instance_id="c1",
            source_zone_id="stack", destination_zone_id="graveyard",
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            destination_tapped=False,
        )
        defaults.update(kwargs)
        return move_resolved_card(self.state, **defaults)

    def test_moves_only_after_verified_resolution(self):
        result = self.move()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.zones[0].cards, ())
        self.assertEqual(result.game_state.zones[2].cards[0].instance_id, "c1")
        self.assertEqual(self.state.zones[0].cards[0].instance_id, "c1")

    def test_incomplete_resolution_is_rejected(self):
        result = self.move(resolution_complete=False)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_unknown_destination_rule_fails_closed(self):
        result = self.move(destination_rule_checked=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_unauthorized_movement_is_rejected(self):
        result = self.move(movement_authorized=False)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_unknown_movement_authority_fails_closed(self):
        result = self.move(movement_authorization_checked=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_destination_tapped_state_is_explicit(self):
        result = self.move(destination_tapped=True)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertTrue(result.game_state.zones[2].cards[0].tapped)

    def test_missing_source_card_is_rejected(self):
        result = self.move(card_instance_id="missing")
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)


if __name__ == "__main__":
    unittest.main()

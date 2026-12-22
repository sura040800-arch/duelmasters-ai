import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneState
from duelmasters_ai.rules.discard_action import discard_one_from_own_hand
from duelmasters_ai.rules.status import DecisionStatus


class DiscardActionTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("p2-hand", (
                    CardInstance("h1", "card-1", "p2"),
                    CardInstance("h2", "card-2", "p2"),
                ), "p2"),
                ZoneState("p2-grave", (), "p2"),
            ),
            "p1",
        )

    def discard(self, state=None, **overrides):
        args = dict(
            affected_player_id="p2", choosing_player_id="p2",
            hand_zone_id="p2-hand", graveyard_zone_id="p2-grave",
            selected_card_instance_id="h1",
            effect_instruction_verified=True, zone_identities_verified=True,
            replacement_effects_checked=True, no_replacement_applies=True,
        )
        args.update(overrides)
        return discard_one_from_own_hand(state or self.state, **args)

    def test_affected_player_selects_and_discards_one_card(self):
        result = self.discard()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertTrue(result.actually_discarded)
        self.assertEqual(result.discarded_card_instance_id, "h1")
        self.assertEqual(tuple(c.instance_id for c in result.game_state.zones[0].cards), ("h2",))
        self.assertEqual(tuple(c.instance_id for c in result.game_state.zones[1].cards), ("h1",))
        self.assertEqual(tuple(c.instance_id for c in self.state.zones[0].cards), ("h1", "h2"))

    def test_someone_else_cannot_choose_the_affected_players_discard(self):
        result = self.discard(choosing_player_id="p1")
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_card_must_be_in_affected_players_hand(self):
        result = self.discard(selected_card_instance_id="missing")
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_unknown_or_applying_replacement_fails_closed(self):
        for flags in (
            {"replacement_effects_checked": False, "no_replacement_applies": True},
            {"replacement_effects_checked": True, "no_replacement_applies": False},
        ):
            with self.subTest(flags=flags):
                result = self.discard(**flags)
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertEqual(result.game_state, self.state)

    def test_empty_hand_skips_discard_and_preserves_state(self):
        empty = GameState(
            self.state.players,
            (ZoneState("p2-hand", (), "p2"), ZoneState("p2-grave", (), "p2")),
            "p1",
        )
        result = self.discard(state=empty, selected_card_instance_id=None)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertFalse(result.actually_discarded)
        self.assertEqual(result.game_state, empty)

    def test_empty_hand_rejects_selected_card(self):
        empty = GameState(
            self.state.players,
            (ZoneState("p2-hand", (), "p2"), ZoneState("p2-grave", (), "p2")),
            "p1",
        )
        result = self.discard(state=empty, selected_card_instance_id="h1")
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_invalid_zone_ownership_is_rejected(self):
        bad = GameState(
            self.state.players,
            (self.state.zones[0], ZoneState("p2-grave", (), "p1")),
            "p1",
        )
        result = self.discard(state=bad)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, bad)


if __name__ == "__main__":
    unittest.main()

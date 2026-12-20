import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneState


class GameStateStructureTests(unittest.TestCase):
    def setUp(self):
        self.players = (PlayerState("p1"), PlayerState("p2"))
        self.card = CardInstance("instance-1", "official-card-id-1", "p1")

    def test_consistent_state_has_no_structural_errors(self):
        state = GameState(
            players=self.players,
            zones=(ZoneState("zone-a", (self.card,), "p1"), ZoneState("zone-b")),
            active_player_id="p1",
        )
        self.assertEqual(state.validate_structure(), ())

    def test_unknown_active_player_is_rejected_structurally(self):
        state = GameState(self.players, (), "p3")
        self.assertIn("active_player_id が players に存在しません", state.validate_structure())

    def test_duplicate_card_instance_is_reported(self):
        state = GameState(
            self.players,
            (ZoneState("zone-a", (self.card,)), ZoneState("zone-b", (self.card,))),
            "p1",
        )
        self.assertTrue(any("card instance_id が重複" in e for e in state.validate_structure()))

    def test_unknown_card_owner_is_reported(self):
        unknown_owner_card = CardInstance("instance-2", "card-2", "p9")
        state = GameState(self.players, (ZoneState("zone-a", (unknown_owner_card,)),), "p1")
        self.assertTrue(any("owner_id が不明" in e for e in state.validate_structure()))

    def test_boolean_revision_is_rejected(self):
        state = GameState(self.players, (), "p1", revision=True)
        self.assertTrue(any("revision" in e for e in state.validate_structure()))

    def test_non_tuple_player_collection_is_rejected(self):
        state = GameState(list(self.players), (), "p1")
        self.assertTrue(any("players" in e for e in state.validate_structure()))

    def test_malformed_player_element_is_rejected_without_exception(self):
        state = GameState((object(),), (), "p1")
        self.assertTrue(any("不正な要素" in e for e in state.validate_structure()))

    def test_non_boolean_tapped_flag_is_rejected(self):
        malformed = CardInstance("instance-bad", "card-1", "p1", tapped=1)
        state = GameState(self.players, (ZoneState("zone-a", (malformed,)),), "p1")
        self.assertTrue(any("tapped" in e for e in state.validate_structure()))

    def test_negative_revision_is_reported(self):
        state = GameState(self.players, (), "p1", revision=-1)
        self.assertIn("revision は 0 以上である必要があります", state.validate_structure())


if __name__ == "__main__":
    unittest.main()

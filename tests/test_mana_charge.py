import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.mana_charge import perform_mana_charge


class ManaChargeMovementTests(unittest.TestCase):
    def setUp(self):
        self.card = CardInstance("c1", "definition-1", "p1")
        self.state = GameState(
            players=(PlayerState("p1"), PlayerState("p2")),
            zones=(
                ZoneState("hand-p1", (self.card,), "p1", ZoneKind.HAND),
                ZoneState("mana-p1", (), "p1", ZoneKind.MANA),
                ZoneState("hand-p2", (), "p2", ZoneKind.HAND),
                ZoneState("mana-p2", (), "p2", ZoneKind.MANA),
            ),
            active_player_id="p1",
        )
        self.args = dict(
            player_id="p1", hand_zone_id="hand-p1", mana_zone_id="mana-p1",
            card_instance_id="c1", charges_already_made=0,
            allowed_charges_this_step=1, placement_effects_checked=True,
        )

    def test_single_color_card_moves_to_mana_untapped(self):
        result = perform_mana_charge(self.state, **self.args, is_multicolor_card=False)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        hand = next(z for z in result.game_state.zones if z.zone_id == "hand-p1")
        mana = next(z for z in result.game_state.zones if z.zone_id == "mana-p1")
        self.assertEqual(hand.cards, ())
        self.assertEqual(len(mana.cards), 1)
        self.assertFalse(mana.cards[0].tapped)
        self.assertEqual(mana.cards[0].physical_orientation, "inverted")
        self.assertEqual(result.game_state.revision, 1)
        self.assertEqual(len(self.state.zones[0].cards), 1)

    def test_multicolor_card_moves_to_mana_tapped(self):
        result = perform_mana_charge(self.state, **self.args, is_multicolor_card=True)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        mana = next(z for z in result.game_state.zones if z.zone_id == "mana-p1")
        self.assertTrue(mana.cards[0].tapped)
        self.assertEqual(mana.cards[0].physical_orientation, "inverted")

    def test_unchecked_placement_effects_stop_without_mutation(self):
        args = dict(self.args, placement_effects_checked=False)
        result = perform_mana_charge(self.state, **args, is_multicolor_card=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_charge_limit_is_enforced(self):
        args = dict(self.args, charges_already_made=1)
        result = perform_mana_charge(self.state, **args, is_multicolor_card=False)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_cannot_charge_from_opponent_hand(self):
        args = dict(self.args, hand_zone_id="hand-p2")
        result = perform_mana_charge(self.state, **args, is_multicolor_card=False)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_unverified_zone_kinds_stop_without_mutation(self):
        unverified = GameState(
            players=self.state.players,
            zones=(
                ZoneState("hand-p1", (self.card,), "p1"),
                ZoneState("mana-p1", (), "p1", ZoneKind.MANA),
            ),
            active_player_id="p1",
        )
        result = perform_mana_charge(
            unverified, **self.args, is_multicolor_card=False
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, unverified)

    def test_wrong_zone_kinds_stop_without_mutation(self):
        wrong_kinds = GameState(
            players=self.state.players,
            zones=(
                ZoneState("hand-p1", (self.card,), "p1", ZoneKind.DECK),
                ZoneState("mana-p1", (), "p1", ZoneKind.HAND),
            ),
            active_player_id="p1",
        )
        result = perform_mana_charge(
            wrong_kinds, **self.args, is_multicolor_card=False
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, wrong_kinds)

    def test_non_boolean_multicolor_fact_fails_closed(self):
        result = perform_mana_charge(
            self.state, **self.args, is_multicolor_card="false"
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_card_must_exist_in_hand(self):
        args = dict(self.args, card_instance_id="missing")
        result = perform_mana_charge(self.state, **args, is_multicolor_card=False)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)


if __name__ == "__main__":
    unittest.main()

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

    def test_caller_multicolor_boolean_cannot_authorize_single_color_charge(self):
        result = perform_mana_charge(self.state, **self.args, is_multicolor_card=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, self.state)
        self.assertEqual(result.game_state.revision, self.state.revision)
        self.assertEqual(result.game_state.zones, self.state.zones)

    def test_caller_multicolor_boolean_cannot_authorize_multicolor_charge(self):
        result = perform_mana_charge(self.state, **self.args, is_multicolor_card=True)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, self.state)
        self.assertEqual(result.game_state.revision, self.state.revision)
        self.assertEqual(result.game_state.zones, self.state.zones)

    def test_unchecked_placement_effects_stop_without_mutation(self):
        result = perform_mana_charge(
            self.state, **dict(self.args, placement_effects_checked=False),
            is_multicolor_card=False
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, self.state)

    def test_caller_supplied_charge_limit_is_unknown_not_illegal(self):
        result = perform_mana_charge(
            self.state, **dict(self.args, charges_already_made=1),
            is_multicolor_card=False
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, self.state)
        self.assertEqual(result.game_state.revision, self.state.revision)
        self.assertEqual(result.game_state.zones, self.state.zones)

    def test_boolean_charge_counts_are_rejected_as_untrusted_shape(self):
        for field in ("charges_already_made", "allowed_charges_this_step"):
            with self.subTest(field=field):
                args = dict(self.args, **{field: True})
                result = perform_mana_charge(
                    self.state, **args, is_multicolor_card=False
                )
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(result.game_state, self.state)

    def test_cannot_charge_from_opponent_hand(self):
        result = perform_mana_charge(
            self.state, **dict(self.args, hand_zone_id="hand-p2"),
            is_multicolor_card=False
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertIs(result.game_state, self.state)

    def test_unverified_zone_kinds_stop_without_mutation(self):
        unverified = GameState(
            players=self.state.players,
            zones=(
                ZoneState("hand-p1", (self.card,), "p1"),
                ZoneState("mana-p1", (), "p1", ZoneKind.MANA),
            ),
            active_player_id="p1",
        )
        result = perform_mana_charge(unverified, **self.args, is_multicolor_card=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, unverified)

    def test_wrong_zone_kinds_stop_without_mutation(self):
        wrong = GameState(
            players=self.state.players,
            zones=(
                ZoneState("hand-p1", (self.card,), "p1", ZoneKind.DECK),
                ZoneState("mana-p1", (), "p1", ZoneKind.HAND),
            ),
            active_player_id="p1",
        )
        result = perform_mana_charge(wrong, **self.args, is_multicolor_card=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, wrong)

    def test_non_boolean_multicolor_fact_fails_closed(self):
        result = perform_mana_charge(self.state, **self.args, is_multicolor_card="false")
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, self.state)

    def test_card_must_exist_in_hand(self):
        result = perform_mana_charge(
            self.state, **dict(self.args, card_instance_id="missing"),
            is_multicolor_card=False
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertIs(result.game_state, self.state)


if __name__ == "__main__":
    unittest.main()

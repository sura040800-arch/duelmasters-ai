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

    def test_unexpected_state_validation_exception_fails_closed(self):
        class BrokenState:
            def validate_structure(self):
                raise RuntimeError("validator failure")

        broken = BrokenState()
        result = perform_mana_charge(
            broken, **self.args, is_multicolor_card=False
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, broken)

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




class _TrustedManaChargeFixtureAdapter:
    """Test-only adapter; never imported by production modules."""
    @staticmethod
    def apply(state, *, civilizations):
        from duelmasters_ai.rules.mana_charge import _apply_verified_mana_charge_transition
        return _apply_verified_mana_charge_transition(
            state, player_id="p1", hand_zone_id="hand-p1", mana_zone_id="mana-p1",
            card_instance_id="c1", whole_card_civilizations=civilizations,
        )


class VerifiedManaChargeTransitionPrimitiveTests(unittest.TestCase):
    def setUp(self):
        card = CardInstance("c1", "definition-1", "p1")
        self.state = GameState(
            players=(PlayerState("p1"), PlayerState("p2")),
            zones=(ZoneState("hand-p1", (card,), "p1", ZoneKind.HAND),
                   ZoneState("mana-p1", (), "p1", ZoneKind.MANA)),
            active_player_id="p1",
        )

    def test_single_civilization_moves_same_physical_card_untapped(self):
        result = _TrustedManaChargeFixtureAdapter.apply(self.state, civilizations=("火",))
        self.assertIs(result.decision.status, DecisionStatus.LEGAL)
        hand, mana = result.game_state.zones
        self.assertEqual(hand.cards, ())
        self.assertEqual(len(mana.cards), 1)
        self.assertEqual(mana.cards[0].instance_id, self.state.zones[0].cards[0].instance_id)
        self.assertEqual(mana.cards[0].card_definition_id, self.state.zones[0].cards[0].card_definition_id)
        self.assertFalse(mana.cards[0].tapped)
        self.assertEqual(mana.cards[0].physical_orientation, "inverted")
        self.assertEqual(result.game_state.revision, self.state.revision + 1)
        self.assertEqual(self.state.zones[0].cards[0].instance_id, "c1")

    def test_transition_preserves_unrelated_zone_and_physical_card(self):
        unrelated = CardInstance("c2", "definition-2", "p2")
        state = GameState(
            players=(PlayerState("p1"), PlayerState("p2")),
            zones=(
                ZoneState("hand-p1", (self.state.zones[0].cards[0],), "p1", ZoneKind.HAND),
                ZoneState("mana-p1", (), "p1", ZoneKind.MANA),
                ZoneState("graveyard-p2", (unrelated,), "p2", ZoneKind.GRAVEYARD),
            ),
            active_player_id="p1",
        )
        result = _TrustedManaChargeFixtureAdapter.apply(state, civilizations=("火",))
        self.assertIs(result.decision.status, DecisionStatus.LEGAL)
        hand, mana, graveyard = result.game_state.zones
        self.assertEqual(hand.cards, ())
        self.assertEqual(len(mana.cards), 1)
        moved = mana.cards[0]
        self.assertEqual(
            (moved.instance_id, moved.card_definition_id, moved.owner_id),
            ("c1", "definition-1", "p1"),
        )
        self.assertEqual(graveyard, state.zones[2])
        self.assertEqual(
            sum(card.instance_id == "c1"
                for zone in result.game_state.zones for card in zone.cards),
            1,
        )
        self.assertEqual(result.game_state.revision, state.revision + 1)
        self.assertEqual(result.game_state.players, state.players)
        self.assertEqual(result.game_state.active_player_id, state.active_player_id)
        self.assertEqual(result.game_state.compositions, state.compositions)
        self.assertEqual(result.game_state.aura_attachments, state.aura_attachments)
        self.assertEqual(result.game_state.crossgear_attachments, state.crossgear_attachments)
        self.assertEqual(result.game_state.castle_fortifications, state.castle_fortifications)
        self.assertEqual(result.game_state.weapon_attachments, state.weapon_attachments)

    def test_multicolor_enters_mana_tapped_with_exact_physical_identity(self):
        original = self.state.zones[0].cards[0]
        result = _TrustedManaChargeFixtureAdapter.apply(
            self.state, civilizations=("光", "水")
        )
        self.assertIs(result.decision.status, DecisionStatus.LEGAL)
        hand, mana = result.game_state.zones
        self.assertEqual(hand.cards, ())
        self.assertEqual(len(mana.cards), 1)
        moved = mana.cards[0]
        self.assertTrue(moved.tapped)
        self.assertEqual(
            (moved.instance_id, moved.card_definition_id, moved.owner_id,
             moved.physical_orientation, moved.current_face_id),
            (original.instance_id, original.card_definition_id, original.owner_id,
             "inverted", original.current_face_id),
        )
        self.assertEqual(result.game_state.revision, self.state.revision + 1)
        self.assertEqual(self.state.zones[0].cards, (original,))
        self.assertEqual(self.state.zones[1].cards, ())
        self.assertEqual(
            sum(card.instance_id == original.instance_id
                for zone in result.game_state.zones for card in zone.cards),
            1,
        )

    def test_colorless_card_enters_mana_untapped(self):
        result = _TrustedManaChargeFixtureAdapter.apply(self.state, civilizations=())
        self.assertIs(result.decision.status, DecisionStatus.LEGAL)
        self.assertFalse(result.game_state.zones[1].cards[0].tapped)
        self.assertEqual(result.game_state.zones[1].cards[0].physical_orientation, "inverted")

    def test_unresolved_placement_replacement_preserves_identical_state(self):
        from duelmasters_ai.rules.mana_charge import _apply_verified_mana_charge_transition
        result = _apply_verified_mana_charge_transition(
            self.state, player_id="p1", hand_zone_id="hand-p1", mana_zone_id="mana-p1",
            card_instance_id="c1", whole_card_civilizations=("火",),
            placement_effect_ids=("replacement-1",),
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, self.state)
        self.assertEqual(result.game_state.revision, self.state.revision)

    def test_invalid_fixture_civilization_preserves_identical_state(self):
        result = _TrustedManaChargeFixtureAdapter.apply(
            self.state, civilizations=("火", "火")
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, self.state)
        self.assertEqual(result.game_state.revision, self.state.revision)

    def test_public_production_entry_still_cannot_use_fixture_facts(self):
        args = dict(player_id="p1", hand_zone_id="hand-p1", mana_zone_id="mana-p1",
                    card_instance_id="c1", charges_already_made=0,
                    allowed_charges_this_step=1, placement_effects_checked=True)
        result = perform_mana_charge(self.state, **args, is_multicolor_card=False)
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, self.state)


    def test_empty_non_tuple_placement_effect_ids_are_rejected_without_mutation(self):
        from duelmasters_ai.rules.mana_charge import _apply_verified_mana_charge_transition
        result = _apply_verified_mana_charge_transition(
            self.state, player_id="p1", hand_zone_id="hand-p1", mana_zone_id="mana-p1",
            card_instance_id="c1", whole_card_civilizations=("火",),
            placement_effect_ids=[],
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, self.state)
        self.assertEqual(result.game_state.revision, self.state.revision)
        self.assertEqual(result.game_state.zones, self.state.zones)

    def test_duplicate_physical_id_in_unrelated_zone_rejects_transition(self):
        duplicate = CardInstance("c1", "definition-1", "p1")
        state = GameState(
            players=(PlayerState("p1"), PlayerState("p2")),
            zones=(
                ZoneState("hand-p1", (self.state.zones[0].cards[0],), "p1", ZoneKind.HAND),
                ZoneState("mana-p1", (), "p1", ZoneKind.MANA),
                ZoneState("graveyard-p1", (duplicate,), "p1", ZoneKind.GRAVEYARD),
            ),
            active_player_id="p1",
        )
        result = _TrustedManaChargeFixtureAdapter.apply(state, civilizations=("火",))
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, state)
        self.assertEqual(result.game_state.revision, state.revision)
        self.assertEqual(result.game_state.zones, state.zones)


    def test_multicolor_transition_preserves_every_other_card_field(self):
        from dataclasses import replace

        original = self.state.zones[0].cards[0]
        result = _TrustedManaChargeFixtureAdapter.apply(
            self.state, civilizations=("光", "水")
        )
        self.assertIs(result.decision.status, DecisionStatus.LEGAL)
        moved = result.game_state.zones[1].cards[0]
        self.assertEqual(
            moved,
            replace(original, tapped=True, physical_orientation="inverted"),
        )
        self.assertEqual(
            sum(card.instance_id == original.instance_id
                for zone in result.game_state.zones for card in zone.cards),
            1,
        )
        self.assertEqual(result.game_state.revision, self.state.revision + 1)
        self.assertEqual(self.state.zones[0].cards, (original,))


if __name__ == "__main__":
    unittest.main()

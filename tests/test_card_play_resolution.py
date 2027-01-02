import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules.card_play_resolution import resolve_basic_card_play
from duelmasters_ai.rules.status import DecisionStatus


class BasicCardPlayResolutionTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("hand", (CardInstance("c1", "def1", "p1"),), "p1", kind=ZoneKind.HAND),
                ZoneState("battle", (), None, kind=ZoneKind.BATTLE),
                ZoneState("graveyard", (), "p1", kind=ZoneKind.GRAVEYARD),
            ),
            "p1",
        )
        self.original_revision = self.state.revision
        self.original_zones = self.state.zones

    def resolve(self, **overrides):
        args = dict(
            card_kind="creature", card_kind_checked=True,
            player_id="p1", card_instance_id="c1", source_zone_id="hand",
            battle_zone_id="battle", graveyard_zone_id="graveyard",
            summon_completed=True, spell_text_processed_in_order=True,
            replacement_effects_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            creature_enters_tapped=False,
        )
        args.update(overrides)
        return resolve_basic_card_play(self.state, **args)

    def assert_unchanged(self, result):
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.result)
        self.assertEqual(self.state.revision, self.original_revision)
        self.assertIs(self.state.zones, self.original_zones)
        self.assertEqual(self.state.zones[0].cards[0].instance_id, "c1")
        self.assertEqual(self.state.zones[1].cards, ())
        self.assertEqual(self.state.zones[2].cards, ())

    def test_forged_positive_flags_cannot_move_creature(self):
        self.assert_unchanged(self.resolve())

    def test_forged_positive_flags_cannot_move_spell(self):
        self.assert_unchanged(self.resolve(
            card_kind="spell", summon_completed=False,
            spell_text_processed_in_order=True,
        ))

    def test_caller_claimed_no_movement_authority_is_not_a_rule_finding(self):
        self.assert_unchanged(self.resolve(movement_authorized=False))

    def test_unchecked_replacement_effects_do_not_move(self):
        self.assert_unchanged(self.resolve(replacement_effects_checked=False))

    def test_unknown_card_kind_does_not_move(self):
        self.assert_unchanged(self.resolve(card_kind="twin_pact"))

    def test_caller_claimed_completion_cannot_authorize_tapped_entry(self):
        self.assert_unchanged(self.resolve(creature_enters_tapped=True))


if __name__ == "__main__":
    unittest.main()


class TestOnlyOrdinaryCardTransitionTests(unittest.TestCase):
    def setUp(self):
        self.creature = CardInstance(
            "creature-physical", "creature-def", "p1",
            physical_orientation="inverted", current_face_id="creature-face",
        )
        self.spell = CardInstance("spell-physical", "spell-def", "p1")
        self.unrelated = CardInstance("unrelated-physical", "other-def", "p2")
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("hand", (self.creature, self.spell), "p1", ZoneKind.HAND),
                ZoneState("battle", (self.unrelated,), None, ZoneKind.BATTLE),
                ZoneState("graveyard", (), "p1", ZoneKind.GRAVEYARD),
            ),
            "p1",
        )

    def apply(self, card_id, kind, destination, tapped=False):
        from duelmasters_ai.rules.card_play_resolution import (
            _apply_verified_basic_card_play_transition,
        )
        return _apply_verified_basic_card_play_transition(
            self.state,
            player_id="p1",
            card_instance_id=card_id,
            source_zone_id="hand",
            destination_zone_id=destination,
            card_kind=kind,
            creature_enters_tapped=tapped,
        )

    def test_creature_moves_to_battle_preserving_physical_identity(self):
        result = self.apply("creature-physical", "creature", "battle", tapped=True)
        self.assertIs(result.decision.status, DecisionStatus.LEGAL)
        moved = result.result.game_state.zones[1].cards[-1]
        self.assertEqual(moved.instance_id, self.creature.instance_id)
        self.assertEqual(moved.card_definition_id, self.creature.card_definition_id)
        self.assertEqual(moved.owner_id, "p1")
        self.assertTrue(moved.tapped)
        self.assertEqual(moved.physical_orientation, self.creature.physical_orientation)
        self.assertEqual(moved.current_face_id, self.creature.current_face_id)
        self.assertEqual(
            (moved.instance_id, moved.card_definition_id, moved.owner_id,
             moved.physical_orientation, moved.current_face_id),
            (self.creature.instance_id, self.creature.card_definition_id,
             self.creature.owner_id, self.creature.physical_orientation,
             self.creature.current_face_id),
        )
        self.assertEqual(result.result.game_state.revision, self.state.revision + 1)
        self.assertEqual(self.state.zones[0].cards[0], self.creature)
        self.assertEqual(self.state.revision, 0)
        self.assertEqual(
            tuple(card.instance_id for card in result.result.game_state.zones[0].cards),
            ("spell-physical",),
        )
        self.assertEqual(result.result.game_state.zones[1].cards[0], self.unrelated)

    def test_spell_moves_to_owners_graveyard_after_resolution(self):
        result = self.apply("spell-physical", "spell", "graveyard")
        self.assertIs(result.decision.status, DecisionStatus.LEGAL)
        moved = result.result.game_state.zones[2].cards[0]
        self.assertEqual(moved.instance_id, self.spell.instance_id)
        self.assertEqual(moved.card_definition_id, self.spell.card_definition_id)
        self.assertEqual(moved.owner_id, "p1")
        self.assertEqual(result.result.game_state.revision, self.state.revision + 1)
        self.assertEqual(
            tuple(card.instance_id for card in result.result.game_state.zones[0].cards),
            ("creature-physical",),
        )

    def test_wrong_destination_and_missing_card_are_unknown_without_mutation(self):
        for card_id, kind, destination in (
            ("creature-physical", "creature", "graveyard"),
            ("spell-physical", "spell", "battle"),
            ("missing-physical", "creature", "battle"),
        ):
            with self.subTest(card_id=card_id, kind=kind, destination=destination):
                result = self.apply(card_id, kind, destination)
                self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertIsNone(result.result)
                self.assertIs(self.state.zones[0].cards[0], self.creature)
                self.assertEqual(self.state.revision, 0)
                self.assertEqual(self.state.zones[1].cards, (self.unrelated,))
                self.assertEqual(self.state.zones[2].cards, ())

    def test_public_entry_cannot_use_test_only_transition(self):
        result = resolve_basic_card_play(
            self.state,
            card_kind="creature", card_kind_checked=True,
            player_id="p1", card_instance_id="creature-physical",
            source_zone_id="hand", battle_zone_id="battle",
            graveyard_zone_id="graveyard", summon_completed=True,
            spell_text_processed_in_order=True,
            replacement_effects_checked=True,
            movement_authorization_checked=True,
            movement_authorized=True, creature_enters_tapped=False,
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.result)
        self.assertEqual(self.state.revision, 0)
        self.assertEqual(self.state.zones[0].cards, (self.creature, self.spell))
        self.assertEqual(self.state.zones[1].cards, (self.unrelated,))


class TestOrdinaryCardPhysicalStatePreservation(unittest.TestCase):
    def test_spell_move_preserves_tapped_orientation_and_effective_face(self):
        from duelmasters_ai.rules.card_play_resolution import (
            _apply_verified_basic_card_play_transition,
        )
        spell = CardInstance(
            "spell-physical", "spell-def", "p1",
            tapped=True, physical_orientation="inverted",
            current_face_id="spell-face",
        )
        unrelated = CardInstance("other-physical", "other-def", "p2")
        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("hand", (spell,), "p1", ZoneKind.HAND),
                ZoneState("graveyard", (), "p1", ZoneKind.GRAVEYARD),
                ZoneState("other-graveyard", (unrelated,), "p2", ZoneKind.GRAVEYARD),
            ),
            "p1",
        )
        result = _apply_verified_basic_card_play_transition(
            state,
            player_id="p1",
            card_instance_id="spell-physical",
            source_zone_id="hand",
            destination_zone_id="graveyard",
            card_kind="spell",
        )
        self.assertIs(result.decision.status, DecisionStatus.LEGAL)
        moved = result.result.game_state.zones[1].cards[0]
        # CardInstance is immutable and the transition uses dataclasses.replace;
        # physical identity is the stable instance/definition/owner tuple, not
        # Python object identity across an immutable state transition.
        self.assertEqual(moved, spell)
        self.assertEqual(moved.instance_id, spell.instance_id)
        self.assertEqual(moved.card_definition_id, spell.card_definition_id)
        self.assertEqual(moved.owner_id, spell.owner_id)
        self.assertEqual(
            (moved.instance_id, moved.card_definition_id, moved.owner_id,
             moved.tapped, moved.physical_orientation, moved.current_face_id),
            ("spell-physical", "spell-def", "p1", True, "inverted", "spell-face"),
        )
        updated = result.result.game_state
        self.assertEqual(updated.revision, state.revision + 1)
        self.assertEqual(state.zones[0].cards, (spell,))
        self.assertEqual(state.zones[1].cards, ())
        self.assertEqual(updated.zones[2], state.zones[2])
        self.assertEqual(
            sum(card.instance_id == "spell-physical"
                for zone in updated.zones for card in zone.cards),
            1,
        )




class TestOrdinaryCardDuplicatePhysicalIdentity(unittest.TestCase):
    def test_duplicate_instance_in_unrelated_zone_rejects_transition_atomically(self):
        from duelmasters_ai.rules.card_play_resolution import (
            _apply_verified_basic_card_play_transition,
        )
        physical = CardInstance("duplicate-id", "creature-def", "p1")
        duplicate = CardInstance("duplicate-id", "creature-def", "p1")
        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("hand", (physical,), "p1", ZoneKind.HAND),
                ZoneState("battle", (), None, ZoneKind.BATTLE),
                ZoneState("graveyard", (duplicate,), "p1", ZoneKind.GRAVEYARD),
            ),
            "p1",
        )
        result = _apply_verified_basic_card_play_transition(
            state,
            player_id="p1",
            card_instance_id="duplicate-id",
            source_zone_id="hand",
            destination_zone_id="battle",
            card_kind="creature",
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.result)
        self.assertIs(result.result.game_state if result.result else state, state)
        self.assertEqual(state.revision, 0)
        self.assertEqual(state.zones[0].cards, (physical,))
        self.assertEqual(state.zones[1].cards, ())
        self.assertEqual(state.zones[2].cards, (duplicate,))

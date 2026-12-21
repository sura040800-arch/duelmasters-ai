import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneState
from duelmasters_ai.game.card_definition import CardFaceDefinition
from duelmasters_ai.rules.dimension_cards import (
    DimensionAssemblyRecipe, DimensionComponent, validate_dimension_assembly,
    quaon_gerdo_assembly_recipe, validate_quaon_gerdo_assembly,
)
from duelmasters_ai.rules.status import DecisionStatus
from duelmasters_ai.rules.dimension_cards import evaluate_dimension_cell_standalone_execution


class QuaonGerdoOfficialRecipeTests(unittest.TestCase):
    def setUp(self):
        self.graveyard_id = "p1-graveyard"
        self.card_ids = ("q1", "q2", "q3", "q4")
        recipe = quaon_gerdo_assembly_recipe(self.graveyard_id)
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState(
                    self.graveyard_id,
                    tuple(
                        CardInstance(instance_id, component.card_definition_id, "p1")
                        for instance_id, component in zip(self.card_ids, recipe.components)
                    ),
                    "p1",
                ),
                ZoneState("p2-graveyard", (), "p2"),
            ),
            "p1",
        )

    def test_recipe_is_exact_four_cards_one_dark_mana(self):
        recipe = quaon_gerdo_assembly_recipe(self.graveyard_id)
        self.assertEqual(
            tuple(component.card_definition_id for component in recipe.components),
            (
                "dm26rp4-SEC001", "dm26rp4-SEC002",
                "dm26rp4-SEC003", "dm26rp4-SEC004",
            ),
        )
        self.assertEqual(recipe.effective_cost, 1)
        self.assertEqual(recipe.required_civilizations, ("闇",))
        self.assertTrue(recipe.official_recipe_verified)

    def test_all_official_spr_alternate_art_ids_are_accepted(self):
        recipe = quaon_gerdo_assembly_recipe(self.graveyard_id)
        alternate_ids = ("dm26rp4-SPR002", "dm26rp4-SPR003",
                         "dm26rp4-SPR004", "dm26rp4-SPR005")
        state = GameState(
            self.state.players,
            (
                ZoneState(
                    self.graveyard_id,
                    tuple(
                        CardInstance(instance_id, card_id, "p1")
                        for instance_id, card_id in zip(self.card_ids, alternate_ids)
                    ),
                    "p1",
                ),
                self.state.zones[1],
            ),
            "p1",
        )
        result = validate_quaon_gerdo_assembly(
            state, player_id="p1", graveyard_zone_id=self.graveyard_id,
            selected_instance_ids=self.card_ids,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)

    def test_mixed_official_printings_are_accepted(self):
        mixed_ids = ("dm26rp4-SPR002", "dm26rp4-SEC002",
                     "dm26rp4-SPR004", "dm26rp4-SEC004")
        state = GameState(
            self.state.players,
            (
                ZoneState(
                    self.graveyard_id,
                    tuple(
                        CardInstance(instance_id, card_id, "p1")
                        for instance_id, card_id in zip(self.card_ids, mixed_ids)
                    ),
                    "p1",
                ),
                self.state.zones[1],
            ),
            "p1",
        )
        result = validate_quaon_gerdo_assembly(
            state, player_id="p1", graveyard_zone_id=self.graveyard_id,
            selected_instance_ids=self.card_ids,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)

    def test_duplicate_spell_component_does_not_replace_missing_component(self):
        duplicate_ids = ("dm26rp4-SEC001", "dm26rp4-SPR002",
                         "dm26rp4-SEC003", "dm26rp4-SEC004")
        state = GameState(
            self.state.players,
            (
                ZoneState(
                    self.graveyard_id,
                    tuple(
                        CardInstance(instance_id, card_id, "p1")
                        for instance_id, card_id in zip(self.card_ids, duplicate_ids)
                    ),
                    "p1",
                ),
                self.state.zones[1],
            ),
            "p1",
        )
        result = validate_quaon_gerdo_assembly(
            state, player_id="p1", graveyard_zone_id=self.graveyard_id,
            selected_instance_ids=self.card_ids,
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_all_four_exact_cards_in_own_graveyard_make_preflight_plan(self):
        result = validate_quaon_gerdo_assembly(
            self.state,
            player_id="p1",
            graveyard_zone_id=self.graveyard_id,
            selected_instance_ids=self.card_ids,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.effective_cost, 1)
        self.assertEqual(result.required_civilizations, ("闇",))
        self.assertEqual(result.combined_card_definition_id, "dm26rp4-quaon-gerdo-combined")
        # This is only a plan; it must not move or combine physical cards.
        self.assertEqual(self.state.revision, 0)
        self.assertEqual(len(self.state.zones[0].cards), 4)

    def test_missing_or_wrong_component_is_not_a_valid_recipe(self):
        result = validate_quaon_gerdo_assembly(
            self.state,
            player_id="p1",
            graveyard_zone_id=self.graveyard_id,
            selected_instance_ids=("q1", "q2", "q3"),
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_other_players_graveyard_is_rejected(self):
        result = validate_quaon_gerdo_assembly(
            self.state,
            player_id="p1",
            graveyard_zone_id="p2-graveyard",
            selected_instance_ids=self.card_ids,
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_component_owner_does_not_override_its_graveyard_zone(self):
        # Rule 823.2 specifies the player's Graveyard zone, not an additional
        # original-owner restriction on each physical card.
        mixed_owner_state = GameState(
            self.state.players,
            (
                ZoneState(
                    self.graveyard_id,
                    (
                        CardInstance("q1", "dm26rp4-SEC001", "p1"),
                        CardInstance("q2", "dm26rp4-SEC002", "p1"),
                        CardInstance("q3", "dm26rp4-SEC003", "p1"),
                        CardInstance("q4", "dm26rp4-SEC004", "p2"),
                    ),
                    "p1",
                ),
                self.state.zones[1],
            ),
            "p1",
        )
        result = validate_quaon_gerdo_assembly(
            mixed_owner_state,
            player_id="p1",
            graveyard_zone_id=self.graveyard_id,
            selected_instance_ids=self.card_ids,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)


class DimensionAssemblyValidationTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"),),
            (
                ZoneState("cell-zone", (
                    CardInstance("a", "cell-a", "p1"),
                    CardInstance("b", "cell-b", "p1"),
                ), "p1"),
                ZoneState("other-zone", (CardInstance("c", "cell-c", "p1"),), "p1"),
            ),
            "p1",
        )
        self.recipe = DimensionAssemblyRecipe(
            recipe_id="official-example-1",
            components=(
                DimensionComponent("cell-a", "cell-zone"),
                DimensionComponent("cell-b", "cell-zone"),
            ),
            combined_card_definition_id="combined-1",
            combined_face_id="combined-face",
            effective_cost=5,
            required_civilizations=("光", "水"),
            official_recipe_verified=True,
            source_reference="公式カード情報・個別Q&Aの確認記録",
        )

    def validate(self, **kwargs):
        args = dict(
            recipe=self.recipe,
            selected_instance_ids=("a", "b"),
            zone_requirements_checked=True,
            combined_definition_checked=True,
        )
        args.update(kwargs)
        return validate_dimension_assembly(self.state, **args)

    def test_dimension_cell_cannot_be_executed_alone(self):
        cell = CardFaceDefinition(
            "cell", "表示用ラベル", ("ディメンジョン・セル",), ("闇",)
        )
        decision = evaluate_dimension_cell_standalone_execution(cell_face=cell)
        self.assertEqual(decision.status, DecisionStatus.ILLEGAL)
        self.assertIn("823.1b", decision.reason)

    def test_unverified_face_does_not_produce_illegal_decision(self):
        non_cell = CardFaceDefinition(
            "spell", "呪文", ("ディメンジョン呪文",), ("光",), cost=5
        )
        decision = evaluate_dimension_cell_standalone_execution(cell_face=non_cell)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)

    def test_verified_recipe_and_matching_cards_produce_plan_only(self):
        result = self.validate()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.component_instance_ids, ("a", "b"))
        self.assertEqual(result.combined_card_definition_id, "combined-1")
        self.assertEqual(result.effective_cost, 5)
        # Planning must not mutate or replace physical cards.
        self.assertEqual(self.state.zones[0].cards[0].instance_id, "a")
        self.assertEqual(self.state.revision, 0)

    def test_unverified_recipe_is_unknown(self):
        recipe = DimensionAssemblyRecipe(
            **{**self.recipe.__dict__, "official_recipe_verified": False}
        )
        result = self.validate(recipe=recipe)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.combined_card_definition_id)

    def test_unchecked_zone_or_combined_definition_is_unknown(self):
        self.assertEqual(
            self.validate(zone_requirements_checked=False).decision.status,
            DecisionStatus.UNKNOWN,
        )
        self.assertEqual(
            self.validate(combined_definition_checked=False).decision.status,
            DecisionStatus.UNKNOWN,
        )

    def test_wrong_component_or_zone_is_rejected(self):
        self.assertEqual(
            self.validate(selected_instance_ids=("a", "c")).decision.status,
            DecisionStatus.ILLEGAL,
        )

    def test_wrong_component_count_is_rejected(self):
        self.assertEqual(
            self.validate(selected_instance_ids=("a",)).decision.status,
            DecisionStatus.ILLEGAL,
        )

    def test_duplicate_physical_instance_is_unknown(self):
        self.assertEqual(
            self.validate(selected_instance_ids=("a", "a")).decision.status,
            DecisionStatus.UNKNOWN,
        )

    def test_missing_physical_instance_is_rejected(self):
        self.assertEqual(
            self.validate(selected_instance_ids=("a", "missing")).decision.status,
            DecisionStatus.ILLEGAL,
        )


if __name__ == "__main__":
    unittest.main()

import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneState
from duelmasters_ai.game.card_definition import CardFaceDefinition
from duelmasters_ai.rules.dimension_cards import (
    DimensionAssemblyRecipe, DimensionComponent, validate_dimension_assembly,
)
from duelmasters_ai.rules.status import DecisionStatus
from duelmasters_ai.rules.dimension_cards import evaluate_dimension_cell_standalone_execution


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

import unittest

from duelmasters_ai.game.state import CardComposition
from duelmasters_ai.rules.composition_effect_scope import (
    composition_element_effect_targets,
    selected_card_effect_targets,
)


class MultiCardEffectScopeTests(unittest.TestCase):
    def setUp(self):
        self.composition = CardComposition(
            composition_id="dimension-assembly-1",
            structure_kind="dimension_super_creature",
            component_instance_ids=("spell-cell-a", "spell-cell-b", "spell-cell-c", "spell-cell-d"),
            effective_face_id="quaon-gerdo-combined",
        )

    def test_109_2a_selecting_one_physical_card_does_not_select_the_whole_element(self):
        self.assertEqual(
            selected_card_effect_targets("spell-cell-b"),
            ("spell-cell-b",),
        )

    def test_109_2c_element_wide_effect_reaches_all_explicitly_exposed_components(self):
        self.assertEqual(
            composition_element_effect_targets(
                self.composition,
                exposed_component_instance_ids=(
                    "spell-cell-a", "spell-cell-b", "spell-cell-c", "spell-cell-d",
                ),
            ),
            ("spell-cell-a", "spell-cell-b", "spell-cell-c", "spell-cell-d"),
        )

    def test_exposed_subset_preserves_physical_composition_order(self):
        self.assertEqual(
            composition_element_effect_targets(
                self.composition,
                exposed_component_instance_ids=("spell-cell-d", "spell-cell-b"),
            ),
            ("spell-cell-b", "spell-cell-d"),
        )

    def test_related_card_not_declared_as_component_is_not_included(self):
        self.assertIsNone(
            composition_element_effect_targets(
                self.composition,
                exposed_component_instance_ids=(
                    "spell-cell-a", "attached-crossgear",
                ),
            )
        )

    def test_duplicate_or_empty_exposure_fails_closed(self):
        self.assertIsNone(composition_element_effect_targets(
            self.composition,
            exposed_component_instance_ids=("spell-cell-a", "spell-cell-a"),
        ))
        self.assertIsNone(composition_element_effect_targets(
            self.composition,
            exposed_component_instance_ids=(),
        ))

    def test_malformed_selected_card_fails_closed(self):
        self.assertIsNone(selected_card_effect_targets(""))
        self.assertIsNone(selected_card_effect_targets(None))


if __name__ == "__main__":
    unittest.main()

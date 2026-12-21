import unittest

from duelmasters_ai.game.card_definition import CardFaceDefinition
from duelmasters_ai.game.dimension_card_characteristics import (
    project_dimension_card_in_zone,
    project_dimension_card_name,
    project_dimension_combined_face,
    project_dimension_spell_face,
)


class DimensionCardCharacteristicTests(unittest.TestCase):
    def setUp(self):
        # Official Q&A 49932 example pattern: cell side is Darkness,
        # while the spell side may be Fire.
        self.cell = CardFaceDefinition(
            "cell", "display-only-card-label", ("ディメンジョン・セル",), ("闇",)
        )
        self.spell = CardFaceDefinition(
            "spell", "久遠の本質の燎火", ("ディメンジョン呪文",), ("火",), cost=4
        )
        self.combined = CardFaceDefinition(
            "combined", "境界主クゥオーン・ゲルド",
            ("ディメンジョン・スーパー・クリーチャー", "クリーチャー"),
            ("闇",), cost=666, power=666666,
        )

    def test_zone_card_counts_both_cell_and_spell_characteristics(self):
        projected = project_dimension_card_in_zone(
            "physical-1", "graveyard",
            spell_face=self.spell, cell_face=self.cell,
        )
        self.assertIsNotNone(projected)
        self.assertEqual(projected.civilizations, frozenset({"闇", "火"}))
        self.assertEqual(
            projected.card_types,
            frozenset({"ディメンジョン・セル", "ディメンジョン呪文"}),
        )

    def test_official_qa_49932_civilization_examples(self):
        for spell_civilization in ("光", "水", "火", "自然"):
            with self.subTest(spell_civilization=spell_civilization):
                spell = CardFaceDefinition(
                    "spell-" + spell_civilization,
                    "公式Q&A例",
                    ("ディメンジョン呪文",),
                    (spell_civilization,),
                    cost=5,
                )
                cell = CardFaceDefinition(
                    "cell-" + spell_civilization,
                    "表示用ラベル",
                    ("ディメンジョン・セル",),
                    ("闇",),
                )
                projected = project_dimension_card_in_zone(
                    "physical-" + spell_civilization,
                    "graveyard",
                    spell_face=spell,
                    cell_face=cell,
                )
                self.assertIsNotNone(projected)
                self.assertEqual(
                    projected.civilizations,
                    frozenset({"闇", spell_civilization}),
                )

    def test_card_name_uses_spell_side_only_per_official_qa_49933(self):
        self.assertEqual(
            project_dimension_card_name(spell_face=self.spell, cell_face=self.cell),
            "久遠の本質の燎火",
        )
        second_copy_spell = CardFaceDefinition(
            "spell-copy", "久遠の本質の燎火",
            ("ディメンジョン呪文",), ("火",), cost=4,
        )
        second_copy_cell = CardFaceDefinition(
            "cell-copy", "different-cell-label",
            ("ディメンジョン・セル",), ("闇",),
        )
        self.assertEqual(
            project_dimension_card_name(
                spell_face=second_copy_spell, cell_face=second_copy_cell,
            ),
            "久遠の本質の燎火",
        )

    def test_card_name_projection_rejects_unverified_face_roles(self):
        self.assertIsNone(
            project_dimension_card_name(spell_face=self.cell, cell_face=self.spell)
        )

    def test_spell_execution_view_uses_spell_face_only(self):
        projected = project_dimension_spell_face(
            "physical-1", "stack", spell_face=self.spell,
        )
        self.assertIsNotNone(projected)
        self.assertEqual(projected.civilizations, frozenset({"火"}))
        self.assertEqual(projected.card_types, frozenset({"ディメンジョン呪文"}))

    def test_combined_view_uses_combined_face_only(self):
        projected = project_dimension_combined_face(
            "combined-1", "battle", combined_face=self.combined,
        )
        self.assertIsNotNone(projected)
        self.assertEqual(projected.civilizations, frozenset({"闇"}))
        self.assertEqual(
            projected.card_types,
            frozenset({"ディメンジョン・スーパー・クリーチャー", "クリーチャー"}),
        )

    def test_wrong_face_roles_fail_closed(self):
        self.assertIsNone(project_dimension_card_in_zone(
            "physical-1", "graveyard",
            spell_face=self.cell, cell_face=self.spell,
        ))
        self.assertIsNone(project_dimension_spell_face(
            "physical-1", "stack", spell_face=self.cell,
        ))

    def test_same_face_cannot_fill_both_physical_sides(self):
        self.assertIsNone(project_dimension_card_in_zone(
            "physical-1", "graveyard",
            spell_face=self.spell, cell_face=self.spell,
        ))

    def test_missing_instance_or_zone_fails_closed(self):
        self.assertIsNone(project_dimension_card_in_zone(
            "", "graveyard", spell_face=self.spell, cell_face=self.cell,
        ))
        self.assertIsNone(project_dimension_card_in_zone(
            "physical-1", "", spell_face=self.spell, cell_face=self.cell,
        ))


if __name__ == "__main__":
    unittest.main()

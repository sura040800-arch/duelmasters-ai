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
        self.cell = CardFaceDefinition(
            "cell", "表示用ラベル", ("ディメンジョン・セル",), ("闇",)
        )
        self.spell = CardFaceDefinition(
            "spell", "久遠の本質の燎火", ("ディメンジョン呪文",), ("火",), cost=4
        )
        self.combined = CardFaceDefinition(
            "combined", "境界主クゥオーン・ゲルド",
            ("ディメンジョン・スーパー・クリーチャー", "クリーチャー"),
            ("闇",), cost=666, power=666666,
        )

    def test_marker_only_faces_do_not_establish_official_card_identity(self):
        # Structurally valid caller-created faces are not official-source evidence.
        self.assertIsNone(project_dimension_card_in_zone(
            "physical-1", "graveyard",
            spell_face=self.spell, cell_face=self.cell,
        ))
        self.assertIsNone(project_dimension_card_name(
            spell_face=self.spell, cell_face=self.cell,
        ))

    def test_spell_marker_alone_does_not_authorize_projection(self):
        self.assertIsNone(project_dimension_spell_face(
            "physical-1", "stack", spell_face=self.spell,
        ))

    def test_combined_face_marker_alone_does_not_authorize_projection(self):
        self.assertIsNone(project_dimension_combined_face(
            "combined-1", "battle", combined_face=self.combined,
        ))

    def test_wrong_face_roles_remain_rejected(self):
        self.assertIsNone(project_dimension_card_in_zone(
            "physical-1", "graveyard",
            spell_face=self.cell, cell_face=self.spell,
        ))
        self.assertIsNone(project_dimension_card_name(
            spell_face=self.cell, cell_face=self.spell,
        ))

    def test_same_face_cannot_fill_both_physical_sides(self):
        self.assertIsNone(project_dimension_card_in_zone(
            "physical-1", "graveyard",
            spell_face=self.spell, cell_face=self.spell,
        ))

    def test_missing_instance_or_zone_remains_rejected(self):
        self.assertIsNone(project_dimension_card_in_zone(
            "", "graveyard", spell_face=self.spell, cell_face=self.cell,
        ))
        self.assertIsNone(project_dimension_card_in_zone(
            "physical-1", "", spell_face=self.spell, cell_face=self.cell,
        ))


if __name__ == "__main__":
    unittest.main()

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
            "synthetic-cell", "display-only-label",
            ("ディメンジョン・セル",), ("闇",),
        )
        self.spell = CardFaceDefinition(
            "synthetic-spell", "久遠の本質の燎火",
            ("ディメンジョン呪文",), ("火",), cost=4,
        )
        self.combined = CardFaceDefinition(
            "synthetic-combined", "境界主クゥオーン・ゲルド",
            ("ディメンジョン・スーパー・クリーチャー", "クリーチャー"),
            ("闇",), cost=666, power=666666,
        )

    def test_zone_projection_requires_verified_physical_card_provenance(self):
        self.assertIsNone(project_dimension_card_in_zone(
            "physical-1", "graveyard",
            spell_face=self.spell, cell_face=self.cell,
        ))

    def test_name_projection_requires_verified_physical_card_provenance(self):
        self.assertIsNone(project_dimension_card_name(
            spell_face=self.spell, cell_face=self.cell,
        ))

    def test_spell_face_projection_requires_verified_provenance(self):
        self.assertIsNone(project_dimension_spell_face(
            "physical-1", "stack", spell_face=self.spell,
        ))

    def test_combined_face_projection_requires_verified_provenance(self):
        self.assertIsNone(project_dimension_combined_face(
            "combined-1", "battle", combined_face=self.combined,
        ))


if __name__ == "__main__":
    unittest.main()

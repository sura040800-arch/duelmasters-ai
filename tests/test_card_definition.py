import unittest

from duelmasters_ai.game.card_definition import (
    AbilityDefinition, AbilityKind, CardCatalog, CardDefinition, CardFaceDefinition,
)
from duelmasters_ai.game.state import CardInstance


class CardDefinitionTests(unittest.TestCase):
    def test_twin_pact_is_one_physical_definition_with_two_faces(self):
        definition = CardDefinition(
            "tp-001",
            (
                CardFaceDefinition("upper", "上面", ("クリーチャー",)),
                CardFaceDefinition("lower", "下面", ("呪文",)),
            ),
            is_twin_pact=True,
        )
        self.assertEqual((), definition.validate())
        self.assertEqual(2, len(definition.faces))
        self.assertEqual("tp-001", definition.card_definition_id)

    def test_twin_pact_requires_two_faces(self):
        definition = CardDefinition(
            "tp-001",
            (CardFaceDefinition("upper", "上面", ("クリーチャー",)),),
            is_twin_pact=True,
        )
        self.assertTrue(any("2面" in error for error in definition.validate()))

    def test_non_twinpact_multi_face_definition_is_supported(self):
        definition = CardDefinition("dragheart", (CardFaceDefinition("weapon", "ウエポン面", ("ウエポン",)), CardFaceDefinition("dragon", "龍解面", ("クリーチャー",))))
        self.assertEqual((), definition.validate())
        self.assertFalse(definition.is_twin_pact)

    def test_ability_must_reference_existing_face(self):
        definition = CardDefinition(
            "c-1",
            (CardFaceDefinition("front", "カード", ("クリーチャー",)),),
            (AbilityDefinition("a-1", "missing", AbilityKind.TRIGGERED, "出た時"),),
        )
        self.assertTrue(any("source_face_id" in error for error in definition.validate()))

    def test_catalog_checks_instance_definition_reference(self):
        definition = CardDefinition(
            "c-1", (CardFaceDefinition("front", "カード", ("クリーチャー",)),)
        )
        catalog = CardCatalog((definition,))
        instance = CardInstance("instance-1", "unknown", "p1")
        self.assertTrue(any("カタログにありません" in error
                            for error in catalog.validate_instances((instance,))))

    def test_printed_cost_cannot_be_negative(self):
        face = CardFaceDefinition("front", "カード", ("呪文",), cost=-1)
        self.assertTrue(face.validate())


if __name__ == "__main__":
    unittest.main()

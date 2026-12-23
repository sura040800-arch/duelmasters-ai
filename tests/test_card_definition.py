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

    def test_card_definition_rejects_duplicate_ability_ids(self):
        face = CardFaceDefinition("front", "カード", ("クリーチャー",))
        first = AbilityDefinition("same", "front", AbilityKind.TRIGGERED, "出た時")
        second = AbilityDefinition("same", "front", AbilityKind.STATIC, "常在")
        definition = CardDefinition("c1", (face,), (first, second))
        self.assertTrue(any("ability_id が重複" in error for error in definition.validate()))

    def test_distinct_ability_ids_on_same_face_are_valid(self):
        face = CardFaceDefinition("front", "カード", ("クリーチャー",))
        abilities = (
            AbilityDefinition("a1", "front", AbilityKind.TRIGGERED, "出た時"),
            AbilityDefinition("a2", "front", AbilityKind.STATIC, "常在"),
        )
        self.assertEqual((), CardDefinition("c1", (face,), abilities).validate())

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

    def test_malformed_face_fields_return_validation_errors_without_raising(self):
        cases = (
            CardFaceDefinition(None, "カード", ("クリーチャー",)),
            CardFaceDefinition("front", None, ("クリーチャー",)),
            CardFaceDefinition("front", "カード", ["クリーチャー"]),
            CardFaceDefinition("front", "カード", ("クリーチャー",), cost="5"),
            CardFaceDefinition("front", "カード", ("クリーチャー",), power=True),
            CardFaceDefinition("front", "カード", ("クリーチャー",), printed_text=None),
        )
        for face in cases:
            with self.subTest(face=face):
                self.assertTrue(face.validate())

    def test_malformed_ability_fields_return_validation_errors_without_raising(self):
        cases = (
            AbilityDefinition(None, "front", AbilityKind.STATIC, "能力"),
            AbilityDefinition("a1", [], AbilityKind.STATIC, "能力"),
            AbilityDefinition("a1", "front", "static", "能力"),
            AbilityDefinition("a1", "front", AbilityKind.STATIC, None),
            AbilityDefinition("a1", "front", AbilityKind.STATIC, "能力", True),
        )
        for ability in cases:
            with self.subTest(ability=ability):
                self.assertTrue(ability.validate())

    def test_malformed_card_definition_containers_return_errors_without_raising(self):
        cases = (
            CardDefinition("c1", None),
            CardDefinition("c1", [CardFaceDefinition("f", "カード", ("クリーチャー",))]),
            CardDefinition("c1", (object(),)),
            CardDefinition("c1", (), is_twin_pact=True),
            CardDefinition("c1", (CardFaceDefinition("f", "カード", ("クリーチャー",)),), abilities=[object()]),
        )
        for definition in cases:
            with self.subTest(definition=definition):
                self.assertTrue(definition.validate())


    def test_malformed_nested_face_id_does_not_raise(self):
        definition = CardDefinition(
            "c1", (CardFaceDefinition([], "カード", ("クリーチャー",)),)
        )
        self.assertTrue(definition.validate())

    def test_catalog_rejects_malformed_definition_container(self):
        catalog = CardCatalog(None)
        self.assertTrue(catalog.validate_instances(()))

    def test_catalog_rejects_non_card_definitions_and_instances(self):
        catalog = CardCatalog((object(),))
        errors = catalog.validate_instances((object(),))
        self.assertTrue(any("CardDefinition" in error for error in errors))
        self.assertTrue(any("CardInstance" in error for error in errors))

    def test_catalog_rejects_non_iterable_instances(self):
        definition = CardDefinition(
            "c-1", (CardFaceDefinition("front", "カード", ("クリーチャー",)),)
        )
        self.assertTrue(CardCatalog((definition,)).validate_instances(None))

    def test_catalog_rejects_iterators_that_raise_during_iteration(self):
        definition = CardDefinition(
            "c-1", (CardFaceDefinition("front", "カード", ("クリーチャー",)),)
        )

        def broken_iterator():
            yield CardInstance("instance-1", "c-1", "p1")
            raise RuntimeError("broken source")

        errors = CardCatalog((definition,)).validate_instances(broken_iterator())
        self.assertTrue(any("読み取り中にエラー" in error for error in errors))

    def test_catalog_rejects_iterables_that_raise_when_started(self):
        class BrokenIterable:
            def __iter__(self):
                raise RuntimeError("broken iterable")

        definition = CardDefinition(
            "c-1", (CardFaceDefinition("front", "カード", ("クリーチャー",)),)
        )
        errors = CardCatalog((definition,)).validate_instances(BrokenIterable())
        self.assertTrue(any("正常に反復" in error for error in errors))

    def test_catalog_rejects_duplicate_instance_ids(self):
        definition = CardDefinition(
            "c-1", (CardFaceDefinition("front", "カード", ("クリーチャー",)),)
        )
        instances = (
            CardInstance("same", "c-1", "p1"),
            CardInstance("same", "c-1", "p1"),
        )
        self.assertTrue(any("instance_id が重複" in error
                            for error in CardCatalog((definition,)).validate_instances(instances)))

    def test_catalog_rejects_empty_instance_owner_id(self):
        definition = CardDefinition(
            "c-1", (CardFaceDefinition("front", "カード", ("クリーチャー",)),)
        )
        instance = CardInstance("i1", "c-1", "")
        errors = CardCatalog((definition,)).validate_instances((instance,))
        self.assertTrue(any("owner_id が空または不正" in error for error in errors))

    def test_catalog_rejects_non_string_instance_owner_id(self):
        definition = CardDefinition(
            "c-1", (CardFaceDefinition("front", "カード", ("クリーチャー",)),)
        )
        instance = CardInstance("i1", "c-1", None)
        errors = CardCatalog((definition,)).validate_instances((instance,))
        self.assertTrue(any("owner_id が空または不正" in error for error in errors))


    def test_ability_text_must_match_its_source_face_line(self):
        face = CardFaceDefinition(
            "front", "カード", ("クリーチャー",),
            printed_text="ブロッカー\nこのクリーチャーが出た時、1枚引く。",
        )
        ability = AbilityDefinition(
            "a1", "front", AbilityKind.TRIGGERED,
            "このクリーチャーが出た時、1枚引く。", paragraph_index=1,
        )
        self.assertEqual((), CardDefinition("c1", (face,), (ability,)).validate())

    def test_ability_text_mismatch_with_source_face_is_rejected(self):
        face = CardFaceDefinition(
            "front", "カード", ("クリーチャー",),
            printed_text="このクリーチャーが出た時、1枚引く。",
        )
        ability = AbilityDefinition(
            "a1", "front", AbilityKind.TRIGGERED, "カードを2枚引く。",
            paragraph_index=0,
        )
        errors = CardDefinition("c1", (face,), (ability,)).validate()
        self.assertTrue(any("printed_text がカード原文と一致しません" in error for error in errors))

    def test_ability_paragraph_index_outside_source_text_is_rejected(self):
        face = CardFaceDefinition(
            "front", "カード", ("クリーチャー",), printed_text="ブロッカー",
        )
        ability = AbilityDefinition(
            "a1", "front", AbilityKind.STATIC, "ブロッカー", paragraph_index=2,
        )
        errors = CardDefinition("c1", (face,), (ability,)).validate()
        self.assertTrue(any("paragraph_index が印刷テキストの範囲外" in error for error in errors))


    def test_catalog_accepts_instance_face_from_its_card_definition(self):
        definition = CardDefinition(
            "tp-1",
            (
                CardFaceDefinition("upper", "上面", ("クリーチャー",)),
                CardFaceDefinition("lower", "下面", ("呪文",)),
            ),
            is_twin_pact=True,
        )
        instance = CardInstance("i1", "tp-1", "p1", current_face_id="lower")
        self.assertEqual((), CardCatalog((definition,)).validate_instances((instance,)))

    def test_catalog_rejects_instance_face_not_in_its_card_definition(self):
        definition = CardDefinition(
            "tp-1",
            (
                CardFaceDefinition("upper", "上面", ("クリーチャー",)),
                CardFaceDefinition("lower", "下面", ("呪文",)),
            ),
            is_twin_pact=True,
        )
        instance = CardInstance("i1", "tp-1", "p1", current_face_id="other-card-face")
        errors = CardCatalog((definition,)).validate_instances((instance,))
        self.assertTrue(any("current_face_id がカード定義にありません" in error for error in errors))

    def test_catalog_rejects_malformed_instance_face_reference(self):
        definition = CardDefinition(
            "c1", (CardFaceDefinition("front", "カード", ("クリーチャー",)),)
        )
        instance = CardInstance("i1", "c1", "p1", current_face_id=[])
        errors = CardCatalog((definition,)).validate_instances((instance,))
        self.assertTrue(any("current_face_id が空または不正です" in error for error in errors))


if __name__ == "__main__":
    unittest.main()

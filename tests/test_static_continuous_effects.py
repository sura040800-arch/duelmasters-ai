import unittest

from duelmasters_ai.game.static_continuous_effects import (
    CharacteristicCheckTiming, ElementCharacteristics, StaticContinuousEffect,
    applicable_static_effect_ids, zone_entry_characteristics_are_ready,
)


class StaticContinuousEffectTests(unittest.TestCase):
    def setUp(self):
        self.element = ElementCharacteristics(
            "creature-1", "battlefield", frozenset({"光"}), frozenset({"クリーチャー"})
        )

    def test_static_effect_matches_current_characteristics(self):
        effect = StaticContinuousEffect(
            "buff", "source-1", "battlefield", "battlefield",
            required_civilizations=frozenset({"光"}),
            required_card_types=frozenset({"クリーチャー"}),
        )
        self.assertTrue(effect.applies_to(
            self.element, source_current_zone_id="battlefield"
        ))

    def test_static_effect_stops_applying_when_source_leaves_zone(self):
        effect = StaticContinuousEffect(
            "buff", "source-1", "battlefield", "battlefield",
            required_civilizations=frozenset({"光"}),
        )
        self.assertFalse(effect.applies_to(
            self.element, source_current_zone_id="graveyard"
        ))

    def test_newly_qualifying_element_is_found_on_next_evaluation(self):
        effect = StaticContinuousEffect(
            "buff", "source-1", "battlefield", "battlefield",
            required_civilizations=frozenset({"光"}),
        )
        nonmatching = ElementCharacteristics(
            "creature-2", "battlefield", frozenset({"火"}), frozenset({"クリーチャー"})
        )
        self.assertEqual((), applicable_static_effect_ids(
            (effect,), nonmatching, source_zones={"source-1": "battlefield"}
        ))
        now_matching = ElementCharacteristics(
            "creature-2", "battlefield", frozenset({"光"}), frozenset({"クリーチャー"})
        )
        self.assertEqual(("buff",), applicable_static_effect_ids(
            (effect,), now_matching, source_zones={"source-1": "battlefield"}
        ))

    def test_multiple_effects_are_returned_together(self):
        effects = (
            StaticContinuousEffect("a", "source-a", "battlefield", "battlefield",
                                   required_civilizations=frozenset({"光"})),
            StaticContinuousEffect("b", "source-b", "battlefield", "battlefield",
                                   required_card_types=frozenset({"クリーチャー"})),
        )
        self.assertEqual(("a", "b"), applicable_static_effect_ids(
            effects, self.element,
            source_zones={"source-a": "battlefield", "source-b": "battlefield"},
        ))

    def test_608_3c_characteristics_precede_entered_zone_triggers(self):
        self.assertFalse(zone_entry_characteristics_are_ready(
            CharacteristicCheckTiming.ZONE_ENTRY_CHARACTERISTICS
        ))
        self.assertTrue(zone_entry_characteristics_are_ready(
            CharacteristicCheckTiming.ENTERED_ZONE_TRIGGERS
        ))

    def test_duplicate_effect_ids_fail_closed(self):
        effect = StaticContinuousEffect("same", "s1", "battlefield", "battlefield")
        with self.assertRaises(ValueError):
            applicable_static_effect_ids(
                (effect, effect), self.element, source_zones={"s1": "battlefield"}
            )


if __name__ == "__main__":
    unittest.main()

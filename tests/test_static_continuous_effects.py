import unittest

from duelmasters_ai.game.card_definition import AbilityDefinition, AbilityKind, CardDefinition, CardFaceDefinition

from duelmasters_ai.game.static_continuous_effects import (
    CharacteristicCheckTiming, ElementCharacteristics, StaticContinuousEffect,
    applicable_static_effect_ids, zone_entry_characteristics_are_ready,
    PowerModifier, project_power, project_static_power, AbilityModifier, project_abilities, project_static_abilities, project_static_characteristics, project_card_face_characteristics,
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


    def test_additive_power_modifiers_apply_simultaneously(self):
        result = project_power(
            base_power=4000,
            applicable_effect_ids=("a", "b"),
            modifiers=(PowerModifier("a", 1000), PowerModifier("b", 2000)),
        )
        self.assertEqual(7000, result.effective_power)
        self.assertEqual(("a", "b"), result.applied_effect_ids)

    def test_unknown_base_power_fails_closed(self):
        self.assertIsNone(project_power(
            base_power=None,
            applicable_effect_ids=("a",),
            modifiers=(PowerModifier("a", 1000),),
        ))

    def test_missing_or_duplicate_modifier_fails_closed(self):
        self.assertIsNone(project_power(
            base_power=4000,
            applicable_effect_ids=("a", "b"),
            modifiers=(PowerModifier("a", 1000),),
        ))
        self.assertIsNone(project_power(
            base_power=4000,
            applicable_effect_ids=("a",),
            modifiers=(PowerModifier("a", 1000), PowerModifier("a", 2000)),
        ))

    def test_non_applicable_modifier_is_not_applied(self):
        result = project_power(
            base_power=4000,
            applicable_effect_ids=("a",),
            modifiers=(PowerModifier("a", 1000), PowerModifier("b", 9000)),
        )
        self.assertEqual(5000, result.effective_power)
        self.assertEqual(("a",), result.applied_effect_ids)


    def test_static_applicability_drives_power_projection(self):
        effects = (
            StaticContinuousEffect(
                "light-buff", "source-1", "battlefield", "battlefield",
                required_civilizations=frozenset({"光"}),
            ),
            StaticContinuousEffect(
                "fire-buff", "source-2", "battlefield", "battlefield",
                required_civilizations=frozenset({"火"}),
            ),
        )
        result = project_static_power(
            element=self.element,
            base_power=3000,
            effects=effects,
            source_zones={"source-1": "battlefield", "source-2": "battlefield"},
            modifiers=(PowerModifier("light-buff", 2000), PowerModifier("fire-buff", 5000)),
        )
        self.assertEqual(5000, result.effective_power)
        self.assertEqual(("light-buff",), result.applied_effect_ids)

    def test_static_power_projection_stops_when_source_leaves_zone(self):
        effect = StaticContinuousEffect(
            "buff", "source-1", "battlefield", "battlefield",
        )
        result = project_static_power(
            element=self.element,
            base_power=3000,
            effects=(effect,),
            source_zones={"source-1": "graveyard"},
            modifiers=(PowerModifier("buff", 2000),),
        )
        self.assertEqual(3000, result.effective_power)
        self.assertEqual((), result.applied_effect_ids)


    def test_explicit_ability_grant_and_removal(self):
        result = project_abilities(
            base_ability_ids=frozenset({"blocker", "draw"}),
            applicable_effect_ids=("grant", "remove"),
            modifiers=(
                AbilityModifier("grant", grant_ability_ids=frozenset({"shield_trigger"})),
                AbilityModifier("remove", remove_ability_ids=frozenset({"draw"})),
            ),
        )
        self.assertEqual(
            frozenset({"blocker", "shield_trigger"}),
            result.effective_ability_ids,
        )

    def test_conflicting_simultaneous_ability_changes_fail_closed(self):
        result = project_abilities(
            base_ability_ids=frozenset({"blocker"}),
            applicable_effect_ids=("grant", "remove"),
            modifiers=(
                AbilityModifier("grant", grant_ability_ids=frozenset({"draw"})),
                AbilityModifier("remove", remove_ability_ids=frozenset({"draw"})),
            ),
        )
        self.assertIsNone(result)

    def test_static_applicability_drives_ability_projection(self):
        effect = StaticContinuousEffect(
            "grant", "source-1", "battlefield", "battlefield",
            required_civilizations=frozenset({"光"}),
        )
        result = project_static_abilities(
            base_ability_ids=frozenset({"blocker"}),
            element=self.element,
            effects=(effect,),
            source_zones={"source-1": "battlefield"},
            modifiers=(AbilityModifier("grant", grant_ability_ids=frozenset({"draw"})),),
        )
        self.assertEqual(frozenset({"blocker", "draw"}), result.effective_ability_ids)

    def test_missing_or_duplicate_ability_modifier_fails_closed(self):
        self.assertIsNone(project_abilities(
            base_ability_ids=frozenset(),
            applicable_effect_ids=("a",),
            modifiers=(),
        ))
        self.assertIsNone(project_abilities(
            base_ability_ids=frozenset(),
            applicable_effect_ids=("a",),
            modifiers=(AbilityModifier("a"), AbilityModifier("a")),
        ))


    def test_combined_projection_uses_same_applicable_effect_snapshot(self):
        effect = StaticContinuousEffect(
            "boost", "source-1", "battlefield", "battlefield",
            required_civilizations=frozenset({"光"}),
        )
        result = project_static_characteristics(
            element=self.element,
            base_power=3000,
            base_ability_ids=frozenset({"blocker"}),
            effects=(effect,),
            source_zones={"source-1": "battlefield"},
            power_modifiers=(PowerModifier("boost", 2000),),
            ability_modifiers=(
                AbilityModifier("boost", grant_ability_ids=frozenset({"draw"})),
            ),
        )
        self.assertEqual("creature-1", result.element_instance_id)
        self.assertEqual(5000, result.power.effective_power)
        self.assertEqual(frozenset({"blocker", "draw"}), result.abilities.effective_ability_ids)
        self.assertEqual(("boost",), result.applied_effect_ids)

    def test_combined_projection_fails_if_one_characteristic_is_unknown(self):
        effect = StaticContinuousEffect(
            "boost", "source-1", "battlefield", "battlefield",
        )
        result = project_static_characteristics(
            element=self.element,
            base_power=None,
            base_ability_ids=frozenset({"blocker"}),
            effects=(effect,),
            source_zones={"source-1": "battlefield"},
            power_modifiers=(PowerModifier("boost", 2000),),
            ability_modifiers=(AbilityModifier("boost"),),
        )
        self.assertIsNone(result)


    def test_selected_twin_pact_face_projects_only_its_own_characteristics(self):
        definition = CardDefinition(
            "tp-1",
            (
                CardFaceDefinition("upper", "上", ("クリーチャー",), ("光",), power=4000),
                CardFaceDefinition("lower", "下", ("呪文",), ("水",), power=None),
            ),
            (
                AbilityDefinition("upper-ability", "upper", AbilityKind.STATIC, "上面能力"),
                AbilityDefinition("lower-ability", "lower", AbilityKind.SPELL, "下面能力"),
            ),
            is_twin_pact=True,
        )
        effect = StaticContinuousEffect(
            "upper-only", "source", "battlefield", "battlefield",
            required_civilizations=frozenset({"光"}),
        )
        result = project_card_face_characteristics(
            definition=definition,
            face_id="upper",
            instance_id="physical-card-1",
            zone_id="battlefield",
            effects=(effect,),
            source_zones={"source": "battlefield"},
            power_modifiers=(PowerModifier("upper-only", 1000),),
            ability_modifiers=(AbilityModifier("upper-only"),),
        )
        self.assertEqual("physical-card-1", result.element_instance_id)
        self.assertEqual(5000, result.power.effective_power)
        self.assertEqual(frozenset({"upper-ability"}), result.abilities.base_ability_ids)

    def test_missing_or_ambiguous_face_selection_fails_closed(self):
        definition = CardDefinition(
            "tp-1",
            (
                CardFaceDefinition("upper", "上", ("クリーチャー",), power=4000),
                CardFaceDefinition("lower", "下", ("呪文",)),
            ),
            is_twin_pact=True,
        )
        kwargs = dict(
            definition=definition,
            instance_id="physical-card-1",
            zone_id="battlefield",
            effects=(),
            source_zones={},
            power_modifiers=(),
            ability_modifiers=(),
        )
        self.assertIsNone(project_card_face_characteristics(face_id="unknown", **kwargs))
        self.assertIsNone(project_card_face_characteristics(face_id="", **kwargs))


if __name__ == "__main__":
    unittest.main()

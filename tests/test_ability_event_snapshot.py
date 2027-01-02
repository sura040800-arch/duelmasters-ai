import unittest

from duelmasters_ai.game.static_continuous_effects import (
    AbilityModifier, ElementCharacteristics, StaticContinuousEffect,
)
from duelmasters_ai.rules.ability_event_snapshot import snapshot_effective_abilities
from duelmasters_ai.rules.status import DecisionStatus


class AbilityEventSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.element = ElementCharacteristics(
            "creature-1", "battle", frozenset({"光"}), frozenset({"クリーチャー"})
        )

    def test_snapshots_printed_and_granted_abilities(self):
        effect = StaticContinuousEffect(
            "grant", "source-1", "battle", "battle",
            required_civilizations=frozenset({"光"}),
        )
        result = snapshot_effective_abilities(
            subject_instance_id="creature-1",
            event_id="attack-1",
            base_ability_ids=frozenset({"attack"}),
            element=self.element,
            effects=(effect,),
            source_zones={"source-1": "battle"},
            modifiers=(AbilityModifier("grant", grant_ability_ids=frozenset({"blocker"})),),
        )
        self.assertEqual(DecisionStatus.LEGAL, result.decision.status)
        self.assertTrue(result.snapshot.has_ability("attack"))
        self.assertTrue(result.snapshot.has_ability("blocker"))
        self.assertEqual(("grant",), result.snapshot.applied_effect_ids)
        self.assertTrue(result.snapshot.is_verified())

    def test_source_leaving_zone_removes_static_grant_at_snapshot_time(self):
        effect = StaticContinuousEffect("grant", "source-1", "battle", "battle")
        result = snapshot_effective_abilities(
            subject_instance_id="creature-1",
            event_id="attack-1",
            base_ability_ids=frozenset({"attack"}),
            element=self.element,
            effects=(effect,),
            source_zones={"source-1": "graveyard"},
            modifiers=(AbilityModifier("grant", grant_ability_ids=frozenset({"blocker"})),),
        )
        self.assertEqual(DecisionStatus.LEGAL, result.decision.status)
        self.assertTrue(result.snapshot.is_verified())
        self.assertFalse(result.snapshot.has_ability("blocker"))

    def test_directly_constructed_snapshot_is_not_verified(self):
        from duelmasters_ai.rules.ability_event_snapshot import AbilityEventSnapshot

        snapshot = AbilityEventSnapshot(
            subject_instance_id="creature-1",
            event_id="attack-1",
            effective_ability_ids=frozenset({"attack"}),
            applied_effect_ids=(),
        )
        self.assertFalse(snapshot.is_verified())

    def test_conflicting_effects_return_unknown(self):
        effects = (
            StaticContinuousEffect("grant", "s1", "battle", "battle"),
            StaticContinuousEffect("remove", "s2", "battle", "battle"),
        )
        result = snapshot_effective_abilities(
            subject_instance_id="creature-1",
            event_id="attack-1",
            base_ability_ids=frozenset({"attack"}),
            element=self.element,
            effects=effects,
            source_zones={"s1": "battle", "s2": "battle"},
            modifiers=(
                AbilityModifier("grant", grant_ability_ids=frozenset({"attack"})),
                AbilityModifier("remove", remove_ability_ids=frozenset({"attack"})),
            ),
        )
        self.assertEqual(DecisionStatus.UNKNOWN, result.decision.status)
        self.assertIsNone(result.snapshot)

    def test_missing_modifier_for_applicable_effect_returns_unknown(self):
        effect = StaticContinuousEffect("grant", "s1", "battle", "battle")
        result = snapshot_effective_abilities(
            subject_instance_id="creature-1",
            event_id="attack-1",
            base_ability_ids=frozenset({"attack"}),
            element=self.element,
            effects=(effect,),
            source_zones={"s1": "battle"},
            modifiers=(),
        )
        self.assertEqual(DecisionStatus.UNKNOWN, result.decision.status)
        self.assertIsNone(result.snapshot)

    def test_subject_mismatch_returns_unknown(self):
        result = snapshot_effective_abilities(
            subject_instance_id="other",
            event_id="attack-1",
            base_ability_ids=frozenset({"attack"}),
            element=self.element,
            effects=(),
            source_zones={},
            modifiers=(),
        )
        self.assertEqual(DecisionStatus.UNKNOWN, result.decision.status)


if __name__ == "__main__":
    unittest.main()

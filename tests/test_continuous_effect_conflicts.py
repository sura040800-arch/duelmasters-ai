import unittest

from duelmasters_ai.rules.continuous_effect_conflicts import (
    AbilitySuppressionEffect, SuppressionSourceKind,
    resolve_mutual_suppression, resolve_self_suppression,
)
from duelmasters_ai.rules.status import DecisionStatus


class ContinuousEffectConflictTests(unittest.TestCase):
    def effect(self, effect_id, ability_id, target, order, kind=SuppressionSourceKind.BATTLEFIELD_ELEMENT):
        return AbilitySuppressionEffect(
            effect_id, effect_id, kind, order, (target,), ability_id
        )

    def test_608_4_effect_can_ignore_its_own_generating_ability(self):
        effect = self.effect("effect-a", "ability-a", "ability-a", 1)
        result = resolve_self_suppression(effect)
        self.assertEqual(DecisionStatus.LEGAL, result.decision.status)
        self.assertEqual(("ability-a",), result.ignored_ability_ids)
        self.assertEqual("effect-a", result.active_effect_id)

    def test_608_5_earlier_battlefield_element_wins_mutual_suppression(self):
        earlier = self.effect("earlier", "ability-a", "ability-b", 2)
        later = self.effect("later", "ability-b", "ability-a", 7)
        result = resolve_mutual_suppression(earlier, later)
        self.assertEqual(DecisionStatus.LEGAL, result.decision.status)
        self.assertEqual("earlier", result.active_effect_id)
        self.assertEqual("later", result.ignored_effect_id)
        self.assertEqual(("ability-b",), result.ignored_ability_ids)

    def test_608_5_earlier_resolved_spell_ability_wins(self):
        kind = SuppressionSourceKind.RESOLVED_SPELL_ABILITY
        earlier = self.effect("spell-1", "ability-a", "ability-b", 1, kind)
        later = self.effect("spell-2", "ability-b", "ability-a", 2, kind)
        self.assertEqual("spell-1", resolve_mutual_suppression(
            earlier, later
        ).active_effect_id)

    def test_mixed_source_kinds_return_unknown(self):
        first = self.effect("element", "ability-a", "ability-b", 1)
        second = self.effect("spell", "ability-b", "ability-a", 2,
                             SuppressionSourceKind.RESOLVED_SPELL_ABILITY)
        self.assertEqual(DecisionStatus.UNKNOWN,
                         resolve_mutual_suppression(first, second).decision.status)

    def test_non_mutual_relationship_returns_unknown(self):
        first = self.effect("first", "ability-a", "ability-b", 1)
        second = self.effect("second", "ability-b", "other", 2)
        self.assertEqual(DecisionStatus.UNKNOWN,
                         resolve_mutual_suppression(first, second).decision.status)


if __name__ == "__main__":
    unittest.main()

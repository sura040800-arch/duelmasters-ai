import unittest

from duelmasters_ai.game.continuous_effects import CardIdentityOverlay
from duelmasters_ai.game.effect_state import ContinuousEffectState


class ContinuousEffectStateIndexTests(unittest.TestCase):
    def test_identity_overlay_changes_lookup_without_mutating_card_instance(self):
        state = ContinuousEffectState((
            CardIdentityOverlay("instance-1", "represented-card", "effect-1"),
        ))
        self.assertEqual(
            "represented-card",
            state.represented_definition_id("instance-1", "printed-card"),
        )
        self.assertEqual(
            "printed-card",
            state.represented_definition_id("instance-2", "printed-card"),
        )

    def test_overlay_references_are_validated(self):
        state = ContinuousEffectState((
            CardIdentityOverlay("missing-instance", "missing-definition", "effect-1"),
        ))
        errors = state.validate({"known-instance"}, {"known-definition"})
        self.assertEqual(2, len(errors))

    def test_duplicate_overlays_for_same_instance_are_rejected(self):
        state = ContinuousEffectState((
            CardIdentityOverlay("instance-1", "definition-a", "effect-a"),
            CardIdentityOverlay("instance-1", "definition-b", "effect-b"),
        ))
        self.assertTrue(any("複数" in error for error in state.validate(
            {"instance-1"}, {"definition-a", "definition-b"}
        )))

    def test_lookup_fails_closed_for_ambiguous_overlay(self):
        state = ContinuousEffectState((
            CardIdentityOverlay("instance-1", "definition-a", "effect-a"),
            CardIdentityOverlay("instance-1", "definition-b", "effect-b"),
        ))
        with self.assertRaises(ValueError):
            state.represented_definition_id("instance-1", "printed")


if __name__ == "__main__":
    unittest.main()

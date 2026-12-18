import unittest

from duelmasters_ai.game import (
    CardIdentityOverlay,
    LeaveShieldReturnWatch,
    ShieldOriginLink,
)


class ContinuousEffectStateTests(unittest.TestCase):
    def test_identity_overlay_keeps_instance_and_represented_definition_separate(self):
        overlay = CardIdentityOverlay("memoatta-1", "artel-definition", "memoatta-effect-1")
        self.assertEqual(overlay.affected_instance_id, "memoatta-1")
        self.assertEqual(overlay.represented_definition_id, "artel-definition")

    def test_shield_origin_link_preserves_exact_source_relationship(self):
        link = ShieldOriginLink("shield-1", "memoatta-1", "memoatta-effect-1")
        self.assertEqual(link.shield_instance_id, "shield-1")
        self.assertEqual(link.source_card_instance_id, "memoatta-1")

    def test_return_watch_can_be_consumed_only_once(self):
        watch = LeaveShieldReturnWatch("shield-1", "memoatta-1", "memoatta-effect-1")
        consumed = watch.consume()
        self.assertTrue(consumed.consumed)
        self.assertFalse(watch.consumed)
        with self.assertRaises(ValueError):
            consumed.consume()

    def test_empty_identifiers_are_rejected(self):
        with self.assertRaises(ValueError):
            CardIdentityOverlay("", "definition", "effect")
        with self.assertRaises(ValueError):
            ShieldOriginLink("shield", "", "effect")
        with self.assertRaises(ValueError):
            LeaveShieldReturnWatch("shield", "card", "")


if __name__ == "__main__":
    unittest.main()

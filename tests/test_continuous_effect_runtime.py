import unittest

from duelmasters_ai.game.continuous_effect_runtime import (
    ContinuousEffectDuration, ContinuousEffectOrigin, ContinuousEffectRecord,
    snapshot_resolution_values,
)


class ContinuousEffectRuntimeTests(unittest.TestCase):
    def test_resolved_effect_until_turn_end_expires_on_next_turn(self):
        effect = ContinuousEffectRecord(
            "e1", ContinuousEffectOrigin.RESOLVED_ABILITY,
            ContinuousEffectDuration.UNTIL_TURN_END, "card1", "turn1",
        )
        self.assertTrue(effect.is_active(current_turn_id="turn1"))
        self.assertFalse(effect.is_active(current_turn_id="turn2"))

    def test_resolved_effect_without_explicit_duration_can_last_until_game_end(self):
        effect = ContinuousEffectRecord(
            "e1", ContinuousEffectOrigin.RESOLVED_ABILITY,
            ContinuousEffectDuration.UNTIL_GAME_END, "card1", "turn1",
        )
        self.assertTrue(effect.is_active(current_turn_id="turn8"))
        self.assertFalse(effect.is_active(current_turn_id="turn8", game_ended=True))

    def test_static_effect_tracks_source_zone_continuously(self):
        effect = ContinuousEffectRecord(
            "e1", ContinuousEffectOrigin.STATIC_ABILITY,
            ContinuousEffectDuration.SOURCE_IN_ZONE, "card1", "turn1",
            source_zone_id="battlefield",
        )
        self.assertTrue(effect.is_active(
            current_turn_id="turn2", source_current_zone_id="battlefield"
        ))
        self.assertFalse(effect.is_active(
            current_turn_id="turn2", source_current_zone_id="graveyard"
        ))

    def test_unknown_duration_fails_closed(self):
        effect = ContinuousEffectRecord(
            "e1", ContinuousEffectOrigin.RESOLVED_ABILITY,
            ContinuousEffectDuration.UNKNOWN, "card1", "turn1",
        )
        self.assertIsNone(effect.is_active(current_turn_id="turn1"))

    def test_static_effect_requires_corresponding_zone(self):
        effect = ContinuousEffectRecord(
            "e1", ContinuousEffectOrigin.STATIC_ABILITY,
            ContinuousEffectDuration.SOURCE_IN_ZONE, "card1", "turn1",
        )
        self.assertTrue(effect.validate())

    def test_resolution_values_are_snapshotted_and_duplicate_keys_rejected(self):
        values = snapshot_resolution_values((("count", 3), ("power", 5000)))
        self.assertEqual((("count", 3), ("power", 5000)), values)
        with self.assertRaises(ValueError):
            snapshot_resolution_values((("count", 3), ("count", 4)))


if __name__ == "__main__":
    unittest.main()

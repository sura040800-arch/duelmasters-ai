import unittest

from duelmasters_ai.game import (
    CardInstance, CrossgearAttachment, GameState, PlayerState, ZoneState,
)
from duelmasters_ai.rules.power_zero_sba import resolve_power_zero_creatures_batch
from duelmasters_ai.rules.status import DecisionStatus


class PowerZeroSBATests(unittest.TestCase):
    def setUp(self):
        self.creature = CardInstance("c1", "creature-def", "p1", tapped=True)
        self.gear = CardInstance("g1", "crossgear-def", "p1")
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("battle", (self.creature, self.gear), None),
                ZoneState("gy1", (), "p1"),
                ZoneState("gy2", (), "p2"),
            ),
            "p1",
            crossgear_attachments=(CrossgearAttachment("g1", "c1"),),
        )

    def run_batch(self, **overrides):
        args = dict(
            creature_instance_ids=("c1",),
            battle_zone_id="battle",
            graveyard_zone_ids_by_owner={"p1": "gy1"},
            current_power_by_card={"c1": 0},
            creature_type_verified_ids=("c1",),
            all_power_values_verified=True,
            all_creature_types_verified=True,
            destruction_or_leave_prevention_by_card={"c1": False},
            all_destruction_replacements_checked=True,
            destruction_or_leave_prevention_by_card={"c1": False},
        )
        args.update(overrides)
        return resolve_power_zero_creatures_batch(self.state, **args)

    def test_zero_power_creature_is_destroyed_and_crossgear_detaches(self):
        result = self.run_batch()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        zones = {z.zone_id: z for z in result.game_state.zones}
        self.assertEqual(zones["battle"].cards, (self.gear,))
        self.assertEqual(zones["gy1"].cards, (self.creature,))
        self.assertEqual(result.game_state.crossgear_attachments, ())
        self.assertEqual(result.destroyed_instance_ids, ("c1",))

    def test_negative_power_is_also_destroyed(self):
        result = self.run_batch(current_power_by_card={"c1": -1000})
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)

    def test_positive_power_is_illegal(self):
        result = self.run_batch(current_power_by_card={"c1": 1})
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_missing_verification_fails_closed(self):
        result = self.run_batch(all_power_values_verified=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_replacement_effect_requires_dedicated_resolution(self):
        result = self.run_batch(any_destruction_replacement_present=True)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_multiple_creatures_are_moved_in_one_batch(self):
        second = CardInstance("c2", "creature-def-2", "p2")
        state = GameState(
            self.state.players,
            (
                ZoneState("battle", (self.creature, second), None),
                ZoneState("gy1", (), "p1"),
                ZoneState("gy2", (), "p2"),
            ),
            "p1",
        )
        result = resolve_power_zero_creatures_batch(
            state,
            creature_instance_ids=("c1", "c2"),
            battle_zone_id="battle",
            graveyard_zone_ids_by_owner={"p1": "gy1", "p2": "gy2"},
            current_power_by_card={"c1": 0, "c2": -1},
            creature_type_verified_ids=("c1", "c2"),
            all_power_values_verified=True,
            all_creature_types_verified=True,
            all_destruction_replacements_checked=True,
            destruction_or_leave_prevention_by_card={"c1": False, "c2": False},
            destruction_or_leave_prevention_by_card={"c1": False, "c2": False},
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        zones = {z.zone_id: z for z in result.game_state.zones}
        self.assertEqual(zones["battle"].cards, ())
        self.assertEqual(zones["gy1"].cards, (self.creature,))
        self.assertEqual(zones["gy2"].cards, (second,))


    def test_700_3_protected_creature_stays_in_battle_zone(self):
        result = self.run_batch(destruction_or_leave_prevention_by_card={"c1": True})
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state, self.state)
        self.assertEqual(result.destroyed_instance_ids, ())

    def test_700_3_mixed_batch_moves_only_unprotected_creatures(self):
        second = CardInstance("c2", "creature-def-2", "p2")
        state = GameState(
            self.state.players,
            (
                ZoneState("battle", (self.creature, second), None),
                ZoneState("gy1", (), "p1"),
                ZoneState("gy2", (), "p2"),
            ),
            "p1",
        )
        result = resolve_power_zero_creatures_batch(
            state, creature_instance_ids=("c1", "c2"), battle_zone_id="battle",
            graveyard_zone_ids_by_owner={"p1": "gy1", "p2": "gy2"},
            current_power_by_card={"c1": 0, "c2": 0},
            creature_type_verified_ids=("c1", "c2"),
            all_power_values_verified=True, all_creature_types_verified=True,
            all_destruction_replacements_checked=True,
            destruction_or_leave_prevention_by_card={"c1": True, "c2": False},
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        zones = {z.zone_id: z for z in result.game_state.zones}
        self.assertEqual(tuple(c.instance_id for c in zones["battle"].cards), ("c1",))
        self.assertEqual(tuple(c.instance_id for c in zones["gy2"].cards), ("c2",))
        self.assertEqual(result.destroyed_instance_ids, ("c2",))

    def test_missing_700_3_verification_fails_closed(self):
        result = self.run_batch(destruction_or_leave_prevention_by_card={})
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_missing_creature_type_id_fails_closed(self):
        result = self.run_batch(creature_type_verified_ids=())
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)


if __name__ == "__main__":
    unittest.main()

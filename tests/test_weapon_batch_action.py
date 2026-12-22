import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneState
from duelmasters_ai.rules.status import DecisionStatus
from duelmasters_ai.rules.weapon_batch_action import resolve_orphaned_weapons_batch


class WeaponBatchSBATests(unittest.TestCase):
    def setUp(self):
        self.w1 = CardInstance("w1", "dragheart", "p1")
        self.w2 = CardInstance("w2", "dragheart", "p2")
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("battle", (self.w1, self.w2), None),
                ZoneState("gy1", (), "p1"),
                ZoneState("gy2", (), "p2"),
                ZoneState("sd1", (), "p1"),
                ZoneState("sd2", (), "p2"),
            ),
            "p1",
        )

    def run_batch(self, **kwargs):
        args = dict(
            weapon_instance_ids=("w1", "w2"),
            battle_zone_id="battle",
            graveyard_zone_ids_by_owner={"p1": "gy1", "p2": "gy2"},
            super_dimension_zone_ids_by_owner={"p1": "sd1", "p2": "sd2"},
            all_single_weapon_conditions_verified=True,
            all_graveyard_replacements_checked=True,
        )
        args.update(kwargs)
        return resolve_orphaned_weapons_batch(self.state, **args)

    def test_multiple_orphaned_weapons_are_processed_in_one_batch(self):
        result = self.run_batch()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        zones = {z.zone_id: z for z in result.game_state.zones}
        self.assertEqual(zones["battle"].cards, ())
        self.assertEqual(zones["gy1"].cards, ())
        self.assertEqual(zones["gy2"].cards, ())
        self.assertEqual(zones["sd1"].cards, (self.w1,))
        self.assertEqual(zones["sd2"].cards, (self.w2,))
        self.assertEqual(result.events, (
            "weapon_put_into_graveyard", "dragheart_returned_to_super_dimension",
            "weapon_put_into_graveyard", "dragheart_returned_to_super_dimension",
        ))

    def test_unverified_batch_fails_closed(self):
        result = self.run_batch(all_graveyard_replacements_checked=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_replacement_present_fails_closed(self):
        result = self.run_batch(any_graveyard_replacement_present=True)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_duplicate_ids_fail_closed(self):
        result = self.run_batch(weapon_instance_ids=("w1", "w1"))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_non_boolean_verification_flags_fail_closed_without_mutation(self):
        result = self.run_batch(all_single_weapon_conditions_verified="yes")
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_non_boolean_replacement_presence_flag_fails_closed(self):
        result = self.run_batch(any_graveyard_replacement_present=1)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_malformed_owner_destination_map_fails_closed(self):
        result = self.run_batch(graveyard_zone_ids_by_owner=None)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_malformed_battle_zone_id_fails_closed(self):
        result = self.run_batch(battle_zone_id=None)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_unowned_graveyard_fails_closed_without_mutation(self):
        state = GameState(
            self.state.players,
            (
                self.state.zones[0],
                ZoneState("gy1", (), None),
                self.state.zones[2],
                self.state.zones[3],
                self.state.zones[4],
            ),
            self.state.active_player_id,
        )
        result = resolve_orphaned_weapons_batch(
            state,
            weapon_instance_ids=("w1",),
            battle_zone_id="battle",
            graveyard_zone_ids_by_owner={"p1": "gy1"},
            super_dimension_zone_ids_by_owner={"p1": "sd1"},
            all_single_weapon_conditions_verified=True,
            all_graveyard_replacements_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_super_dimension_zone_owner_mismatch_fails_closed_without_mutation(self):
        state = GameState(
            self.state.players,
            (
                self.state.zones[0],
                self.state.zones[1],
                self.state.zones[2],
                ZoneState("sd1", (), "p2"),
                self.state.zones[4],
            ),
            self.state.active_player_id,
        )
        result = resolve_orphaned_weapons_batch(
            state,
            weapon_instance_ids=("w1",),
            battle_zone_id="battle",
            graveyard_zone_ids_by_owner={"p1": "gy1"},
            super_dimension_zone_ids_by_owner={"p1": "sd1"},
            all_single_weapon_conditions_verified=True,
            all_graveyard_replacements_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_same_graveyard_and_super_dimension_zone_fails_closed(self):
        result = self.run_batch(
            graveyard_zone_ids_by_owner={"p1": "gy1", "p2": "gy2"},
            super_dimension_zone_ids_by_owner={"p1": "gy1", "p2": "sd2"},
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)


if __name__ == "__main__":
    unittest.main()

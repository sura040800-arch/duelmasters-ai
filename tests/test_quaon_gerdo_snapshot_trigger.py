import unittest

from duelmasters_ai.rules.quaon_gerdo_snapshot_trigger import (
    collect_quaon_gerdo_attack_trigger_from_snapshot,
)
from duelmasters_ai.rules.triggers import TriggerQueue


class QuaonGerdoSnapshotTriggerTests(unittest.TestCase):
    def test_rejects_unverified_game_state(self):
        queue = TriggerQueue()
        result = collect_quaon_gerdo_attack_trigger_from_snapshot(
            None, None, catalog=None, queue=queue,
            battle_zone_id="battle", attack_event_id="attack-1",
            ability_snapshot=None,
        )
        self.assertIs(result.queue, queue)
        self.assertIsNone(result.trigger_id)
        self.assertEqual(result.decision.status.value, "unknown")

    def test_rejects_caller_constructed_snapshot(self):
        from duelmasters_ai.game.state import GameState, PlayerState
        from duelmasters_ai.rules.ability_event_snapshot import AbilityEventSnapshot
        from duelmasters_ai.rules.attack_declaration import AttackDeclaration, AttackPhase

        state = GameState(
            players=(PlayerState("p1"),),
            zones=(),
            active_player_id="p1",
        )
        declaration = AttackDeclaration(
            phase=AttackPhase.DECLARED,
            attacker_id="composition-1",
            target_id="player-1",
            target_is_player=True,
        )
        snapshot = AbilityEventSnapshot(
            subject_instance_id="composition-1",
            event_id="attack-1",
            effective_ability_ids=frozenset({"quaon-attack"}),
            applied_effect_ids=(),
        )
        queue = TriggerQueue()
        result = collect_quaon_gerdo_attack_trigger_from_snapshot(
            state, declaration, catalog=None, queue=queue,
            battle_zone_id="battle", attack_event_id="attack-1",
            ability_snapshot=snapshot,
        )
        self.assertIs(result.queue, queue)
        self.assertIsNone(result.trigger_id)
        self.assertEqual(result.decision.status.value, "unknown")

    def test_rejects_missing_snapshot(self):
        from duelmasters_ai.game.state import GameState, PlayerState
        from duelmasters_ai.rules.attack_declaration import AttackDeclaration, AttackPhase

        state = GameState(
            players=(PlayerState("p1"),),
            zones=(),
            active_player_id="p1",
        )
        declaration = AttackDeclaration(
            phase=AttackPhase.DECLARED,
            attacker_id="composition-1",
            target_id="player-1",
            target_is_player=True,
        )
        queue = TriggerQueue()
        result = collect_quaon_gerdo_attack_trigger_from_snapshot(
            state, declaration, catalog=None, queue=queue,
            battle_zone_id="battle", attack_event_id="attack-1",
            ability_snapshot=None,
        )
        self.assertIs(result.queue, queue)
        self.assertIsNone(result.trigger_id)
        self.assertEqual(result.decision.status.value, "unknown")


if __name__ == "__main__":
    unittest.main()

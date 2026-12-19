import unittest

from duelmasters_ai.game.state import CardInstance, GameState, PlayerState, ZoneState
from duelmasters_ai.rules.attack_action import tap_declared_attacker
from duelmasters_ai.rules.attack_declaration import AttackDeclaration
from duelmasters_ai.rules.status import DecisionStatus


class AttackActionTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (ZoneState("battle-p1", (CardInstance("a", "creature", "p1"),), "p1"),),
            "p1",
        )
        self.flow, decision = AttackDeclaration().select_attacker(
            "a", eligibility_verified=True
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)

    def test_taps_selected_attacker_and_increments_revision(self):
        result = tap_declared_attacker(
            self.state, self.flow, player_id="p1", battle_zone_id="battle-p1",
            attacker_eligibility_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertTrue(result.game_state.zones[0].cards[0].tapped)
        self.assertEqual(result.game_state.revision, 1)
        self.assertFalse(self.state.zones[0].cards[0].tapped)

    def test_unverified_eligibility_does_not_tap(self):
        result = tap_declared_attacker(
            self.state, self.flow, player_id="p1", battle_zone_id="battle-p1",
            attacker_eligibility_verified=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_wrong_player_does_not_tap(self):
        result = tap_declared_attacker(
            self.state, self.flow, player_id="p2", battle_zone_id="battle-p1",
            attacker_eligibility_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_already_tapped_attacker_does_not_change_state(self):
        state = GameState(
            self.state.players,
            (ZoneState("battle-p1", (CardInstance("a", "creature", "p1", True),), "p1"),),
            "p1",
        )
        result = tap_declared_attacker(
            state, self.flow, player_id="p1", battle_zone_id="battle-p1",
            attacker_eligibility_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, state)


if __name__ == "__main__":
    unittest.main()

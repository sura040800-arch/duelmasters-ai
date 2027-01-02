import unittest

from duelmasters_ai.game.state import CardInstance, GameState, PlayerState, ZoneState
from duelmasters_ai.rules.battle_action import commit_battle_losers
from duelmasters_ai.rules.battle_flow import BattleFlow
from duelmasters_ai.rules.status import DecisionStatus


class BattleActionTests(unittest.TestCase):
    def make_state(self):
        return GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("battle-p1", (CardInstance("a", "creature-a", "p1", True),), "p1"),
                ZoneState("battle-p2", (CardInstance("b", "creature-b", "p2", True),), "p2"),
                ZoneState("grave-p1", (), "p1"),
                ZoneState("grave-p2", (), "p2"),
            ),
            "p1",
        )

    def make_flow(self, a=6000, b=4000):
        flow = BattleFlow()
        flow, _ = flow.submit_before_battle_triggers(all_resolved=True)
        flow, decision = flow.compare_power(
            "a", "b", power_values_verified=True, attacker_power=a,
            defender_power=b, battle_result_modifiers_checked=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        return flow

    def assert_legacy_claims_cannot_move_cards(self, flow, destinations, prevention):
        state = self.make_state()
        result = commit_battle_losers(
            state, flow,
            attacker_zone_id="battle-p1",
            defender_zone_id="battle-p2",
            loser_destination_by_card=destinations,
            destruction_or_leave_prevention_by_card=prevention,
            destruction_and_replacements_checked=True,
            destination_authorization_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, state)
        self.assertEqual(result.game_state.revision, state.revision)
        self.assertEqual(result.game_state.zones, state.zones)
        self.assertEqual(result.game_state.zones[0].cards[0].instance_id, "a")
        self.assertEqual(result.game_state.zones[1].cards[0].instance_id, "b")
        self.assertEqual(result.game_state.zones[2].cards, ())
        self.assertEqual(result.game_state.zones[3].cards, ())

    def test_caller_destination_and_acknowledgements_do_not_authorize_loser_move(self):
        self.assert_legacy_claims_cannot_move_cards(
            self.make_flow(),
            {"b": "grave-p2"},
            {"b": False},
        )

    def test_caller_equal_power_claim_does_not_authorize_both_loser_moves(self):
        self.assert_legacy_claims_cannot_move_cards(
            self.make_flow(4000, 4000),
            {"a": "grave-p1", "b": "grave-p2"},
            {"a": False, "b": False},
        )

    def test_caller_protection_claim_does_not_create_legal_battle_commit(self):
        self.assert_legacy_claims_cannot_move_cards(
            self.make_flow(),
            {},
            {"b": True},
        )


if __name__ == "__main__":
    unittest.main()

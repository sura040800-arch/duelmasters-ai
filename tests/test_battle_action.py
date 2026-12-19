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

    def test_loser_moves_and_winner_stays(self):
        state = self.make_state()
        flow = self.make_flow()
        result = commit_battle_losers(
            state, flow, attacker_zone_id="battle-p1", defender_zone_id="battle-p2",
            loser_destination_by_card={"b": "grave-p2"},
            destruction_and_replacements_checked=True,
            destination_authorization_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(tuple(c.instance_id for c in result.game_state.zones[0].cards), ("a",))
        self.assertEqual(tuple(c.instance_id for c in result.game_state.zones[1].cards), ())
        self.assertEqual(tuple(c.instance_id for c in result.game_state.zones[3].cards), ("b",))
        self.assertEqual(result.game_state.revision, 1)
        self.assertEqual(state.zones[1].cards[0].instance_id, "b")

    def test_equal_power_moves_both_losers(self):
        state = self.make_state()
        result = commit_battle_losers(
            state, self.make_flow(4000, 4000),
            attacker_zone_id="battle-p1", defender_zone_id="battle-p2",
            loser_destination_by_card={"a": "grave-p1", "b": "grave-p2"},
            destruction_and_replacements_checked=True,
            destination_authorization_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.zones[0].cards, ())
        self.assertEqual(result.game_state.zones[1].cards, ())
        self.assertEqual(result.game_state.zones[2].cards[0].instance_id, "a")
        self.assertEqual(result.game_state.zones[3].cards[0].instance_id, "b")

    def test_unverified_replacement_does_not_move_cards(self):
        state = self.make_state()
        result = commit_battle_losers(
            state, self.make_flow(),
            attacker_zone_id="battle-p1", defender_zone_id="battle-p2",
            loser_destination_by_card={"b": "grave-p2"},
            destruction_and_replacements_checked=False,
            destination_authorization_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_missing_loser_destination_does_not_move_cards(self):
        state = self.make_state()
        result = commit_battle_losers(
            state, self.make_flow(4000, 4000),
            attacker_zone_id="battle-p1", defender_zone_id="battle-p2",
            loser_destination_by_card={"b": "grave-p2"},
            destruction_and_replacements_checked=True,
            destination_authorization_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)


if __name__ == "__main__":
    unittest.main()

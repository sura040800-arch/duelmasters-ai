import unittest

from duelmasters_ai.game.state import (
    CardInstance, GameState, PlayerState, ZoneKind, ZoneState,
)
from duelmasters_ai.rules.battle_action import commit_battle_losers
from duelmasters_ai.rules.battle_flow import BattleFlow, BattlePhase
from duelmasters_ai.rules.status import DecisionStatus


class BattleActionTests(unittest.TestCase):
    def make_state(self):
        return GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("battle-p1", (CardInstance("a", "creature-a", "p1", True),),
                          "p1", ZoneKind.BATTLE),
                ZoneState("battle-p2", (CardInstance("b", "creature-b", "p2", True),),
                          "p2", ZoneKind.BATTLE),
                ZoneState("grave-p1", (), "p1", ZoneKind.GRAVEYARD),
                ZoneState("grave-p2", (), "p2", ZoneKind.GRAVEYARD),
            ),
            "p1",
        )

    def make_flow(self, phase=BattlePhase.LOSER_DESTRUCTION):
        return BattleFlow(
            phase=phase, attacker_id="a", defender_id="b",
            winner_id="a", loser_id="b", both_lost=False,
        )

    def commit_with_all_legacy_acknowledgements(self, state, flow):
        return commit_battle_losers(
            state, flow,
            attacker_zone_id="battle-p1",
            defender_zone_id="battle-p2",
            loser_destination_by_card={"b": "grave-p2"},
            destruction_or_leave_prevention_by_card={"b": False},
            destruction_and_replacements_checked=True,
            destination_authorization_checked=True,
        )

    def test_caller_booleans_and_destinations_cannot_authorize_loser_move(self):
        state = self.make_state()
        result = self.commit_with_all_legacy_acknowledgements(state, self.make_flow())
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, state)
        self.assertEqual(state.revision, 0)
        self.assertEqual(tuple(c.instance_id for c in state.zones[1].cards), ("b",))
        self.assertEqual(state.zones[3].cards, ())

    def test_equal_power_test_fixture_cannot_authorize_both_loser_moves(self):
        state = self.make_state()
        flow = BattleFlow(
            phase=BattlePhase.LOSER_DESTRUCTION,
            attacker_id="a", defender_id="b",
            winner_id=None, loser_id=None, both_lost=True,
        )
        result = commit_battle_losers(
            state, flow,
            attacker_zone_id="battle-p1", defender_zone_id="battle-p2",
            loser_destination_by_card={"a": "grave-p1", "b": "grave-p2"},
            destruction_or_leave_prevention_by_card={"a": False, "b": False},
            destruction_and_replacements_checked=True,
            destination_authorization_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, state)
        self.assertEqual(state.revision, 0)
        self.assertEqual(tuple(c.instance_id for c in state.zones[0].cards), ("a",))
        self.assertEqual(tuple(c.instance_id for c in state.zones[1].cards), ("b",))

    def test_missing_or_false_acknowledgements_still_leave_state_unchanged(self):
        state = self.make_state()
        result = commit_battle_losers(
            state, self.make_flow(),
            attacker_zone_id="battle-p1", defender_zone_id="battle-p2",
            loser_destination_by_card={"b": "grave-p2"},
            destruction_or_leave_prevention_by_card={"b": False},
            destruction_and_replacements_checked=False,
            destination_authorization_checked=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, state)

    def test_wrong_phase_is_unknown_and_state_unchanged(self):
        state = self.make_state()
        result = self.commit_with_all_legacy_acknowledgements(
            state, self.make_flow(BattlePhase.BEFORE_BATTLE_TRIGGERS)
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, state)


if __name__ == "__main__":
    unittest.main()

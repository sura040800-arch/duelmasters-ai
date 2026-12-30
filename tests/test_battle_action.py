import unittest

from duelmasters_ai.game.state import (AuraAttachment, CardComposition, CardInstance, CrossgearAttachment, GameState, PlayerState, WeaponAttachment, ZoneKind, ZoneState)
from duelmasters_ai.rules.battle_action import commit_battle_losers
from duelmasters_ai.rules.battle_flow import BattleFlow, BattleParticipantStatus, BattlePhase
from duelmasters_ai.rules.status import DecisionStatus


class BattleActionTests(unittest.TestCase):
    def make_state(self):
        return GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("battle-p1", (CardInstance("a", "creature-a", "p1", True),), "p1", ZoneKind.BATTLE),
                ZoneState("battle-p2", (CardInstance("b", "creature-b", "p2", True),), "p2", ZoneKind.BATTLE),
                ZoneState("grave-p1", (), "p1", ZoneKind.GRAVEYARD),
                ZoneState("grave-p2", (), "p2", ZoneKind.GRAVEYARD),
            ),
            "p1",
        )

    def make_flow(self, a=6000, b=4000):
        # Seed a downstream commit-stage fixture directly. Do not use caller
        # power values/booleans to authorize a production battle winner.
        if a > b:
            winner, loser, both_lost = "a", "b", False
        elif b > a:
            winner, loser, both_lost = "b", "a", False
        else:
            winner, loser, both_lost = None, None, True
        return BattleFlow(
            phase=BattlePhase.LOSER_DESTRUCTION,
            attacker_id="a",
            defender_id="b",
            winner_id=winner,
            loser_id=loser,
            both_lost=both_lost,
        )

    def test_loser_moves_and_winner_stays(self):
        state = self.make_state()
        flow = self.make_flow()
        result = commit_battle_losers(
            state, flow, attacker_zone_id="battle-p1", defender_zone_id="battle-p2",
            loser_destination_by_card={"b": "grave-p2"},
            destruction_or_leave_prevention_by_card={"b": False},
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
            destruction_or_leave_prevention_by_card={"a": False, "b": False},
            destruction_and_replacements_checked=True,
            destination_authorization_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.zones[0].cards, ())
        self.assertEqual(result.game_state.zones[1].cards, ())
        self.assertEqual(result.game_state.zones[2].cards[0].instance_id, "a")
        self.assertEqual(result.game_state.zones[3].cards[0].instance_id, "b")


    def test_battle_loser_detaches_crossgear_but_keeps_it_in_battle_zone(self):
        state = self.make_state()
        gear = CardInstance("g", "crossgear", "p2")
        zones = list(state.zones)
        zones[1] = ZoneState("battle-p2", (zones[1].cards[0], gear), "p2", ZoneKind.BATTLE)
        state = GameState(state.players, tuple(zones), state.active_player_id,
                          crossgear_attachments=(CrossgearAttachment("g", "b"),))
        result = commit_battle_losers(
            state, self.make_flow(), attacker_zone_id="battle-p1",
            defender_zone_id="battle-p2", loser_destination_by_card={"b": "grave-p2"},
            destruction_or_leave_prevention_by_card={"b": False},
            destruction_and_replacements_checked=True,
            destination_authorization_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.crossgear_attachments, ())
        self.assertEqual(tuple(x.instance_id for x in result.game_state.zones[1].cards), ("g",))

    def test_battle_loser_detaches_weapon_for_later_sba(self):
        state = self.make_state()
        weapon = CardInstance("w", "weapon", "p2")
        zones = list(state.zones)
        zones[1] = ZoneState("battle-p2", (zones[1].cards[0], weapon), "p2", ZoneKind.BATTLE)
        state = GameState(state.players, tuple(zones), state.active_player_id,
                          weapon_attachments=(WeaponAttachment("w", "b"),))
        result = commit_battle_losers(
            state, self.make_flow(), attacker_zone_id="battle-p1",
            defender_zone_id="battle-p2", loser_destination_by_card={"b": "grave-p2"},
            destruction_or_leave_prevention_by_card={"b": False},
            destruction_and_replacements_checked=True,
            destination_authorization_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.weapon_attachments, ())
        self.assertEqual(tuple(x.instance_id for x in result.game_state.zones[1].cards), ("w",))

    def test_aura_host_loser_fails_closed_without_splitting_aura(self):
        state = self.make_state()
        aura = CardInstance("au", "aura", "p2")
        zones = list(state.zones)
        zones[1] = ZoneState("battle-p2", (zones[1].cards[0], aura), "p2", ZoneKind.BATTLE)
        state = GameState(state.players, tuple(zones), state.active_player_id,
                          aura_attachments=(AuraAttachment("au", "b", 0),))
        result = commit_battle_losers(
            state, self.make_flow(), attacker_zone_id="battle-p1",
            defender_zone_id="battle-p2", loser_destination_by_card={"b": "grave-p2"},
            destruction_or_leave_prevention_by_card={"b": False},
            destruction_and_replacements_checked=True,
            destination_authorization_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_battle_movement_preserves_unrelated_composition_state(self):
        state = self.make_state()
        extra = CardInstance("x", "other", "p1")
        zones = list(state.zones)
        zones[0] = ZoneState("battle-p1", (zones[0].cards[0], extra), "p1", ZoneKind.BATTLE)
        state = GameState(state.players, tuple(zones), state.active_player_id,
                          compositions=(CardComposition("unrelated", "opaque", ("x",)),))
        result = commit_battle_losers(
            state, self.make_flow(), attacker_zone_id="battle-p1",
            defender_zone_id="battle-p2", loser_destination_by_card={"b": "grave-p2"},
            destruction_or_leave_prevention_by_card={"b": False},
            destruction_and_replacements_checked=True,
            destination_authorization_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.compositions, state.compositions)


    def test_700_3_protected_battle_loser_stays_in_battle_zone(self):
        state = self.make_state()
        result = commit_battle_losers(
            state, self.make_flow(), attacker_zone_id="battle-p1",
            defender_zone_id="battle-p2", loser_destination_by_card={},
            destruction_or_leave_prevention_by_card={"b": True},
            destruction_and_replacements_checked=True,
            destination_authorization_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state, state)

    def test_700_3_equal_power_only_unprotected_loser_is_destroyed(self):
        state = self.make_state()
        result = commit_battle_losers(
            state, self.make_flow(4000, 4000),
            attacker_zone_id="battle-p1", defender_zone_id="battle-p2",
            loser_destination_by_card={"b": "grave-p2"},
            destruction_or_leave_prevention_by_card={"a": True, "b": False},
            destruction_and_replacements_checked=True,
            destination_authorization_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(tuple(c.instance_id for c in result.game_state.zones[0].cards), ("a",))
        self.assertEqual(result.game_state.zones[1].cards, ())
        self.assertEqual(result.game_state.zones[3].cards[0].instance_id, "b")

    def test_missing_700_3_check_fails_closed(self):
        state = self.make_state()
        result = commit_battle_losers(
            state, self.make_flow(), attacker_zone_id="battle-p1",
            defender_zone_id="battle-p2", loser_destination_by_card={"b": "grave-p2"},
            destruction_or_leave_prevention_by_card={},
            destruction_and_replacements_checked=True,
            destination_authorization_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_unverified_replacement_does_not_move_cards(self):
        state = self.make_state()
        result = commit_battle_losers(
            state, self.make_flow(),
            attacker_zone_id="battle-p1", defender_zone_id="battle-p2",
            loser_destination_by_card={"b": "grave-p2"},
            destruction_or_leave_prevention_by_card={"b": False},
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
            destruction_or_leave_prevention_by_card={"b": False},
            destruction_and_replacements_checked=True,
            destination_authorization_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_battle_loser_commit_requires_verified_battle_zone_kinds(self):
        state = self.make_state()
        for invalid_kind in (None, ZoneKind.GRAVEYARD):
            zones = list(state.zones)
            zones[0] = ZoneState("battle-p1", zones[0].cards, "p1", invalid_kind)
            invalid_state = GameState(state.players, tuple(zones), state.active_player_id)
            result = commit_battle_losers(
                invalid_state, self.make_flow(),
                attacker_zone_id="battle-p1", defender_zone_id="battle-p2",
                loser_destination_by_card={"b": "grave-p2"},
                destruction_or_leave_prevention_by_card={"b": False},
                destruction_and_replacements_checked=True,
                destination_authorization_checked=True,
            )
            self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(result.game_state, invalid_state)
            self.assertIs(result.game_state.zones[0].cards[0], invalid_state.zones[0].cards[0])


if __name__ == "__main__":
    unittest.main()

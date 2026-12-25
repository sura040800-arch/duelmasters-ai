import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules.sabaki_z import SabakiZCandidate, declare_verified_sabaki_z
from duelmasters_ai.rules.shield_break import ShieldBreakFlow, ShieldBreakPhase
from duelmasters_ai.rules.status import DecisionStatus


class SabakiZTests(unittest.TestCase):
    def setUp(self):
        self.flow = ShieldBreakFlow(
            phase=ShieldBreakPhase.DECLARE_SABAKI_Z,
            shield_count_at_start=2, break_count=2, selected_shield_ids=("s1", "s2"),
        )
        self.state = GameState(
            (PlayerState("attacker"), PlayerState("defender")),
            (
                ZoneState("hand", (CardInstance("s1", "crest", "defender"),
                                   CardInstance("other", "other", "defender")),
                          "defender", kind=ZoneKind.HAND),
                ZoneState("grave", (), "defender", kind=ZoneKind.GRAVEYARD),
            ), "attacker",
        )
        self.candidate = SabakiZCandidate("s1", "sabaki-1", True, True, True, True, True)

    def declare(self, flow=None, state=None, candidate=None, **overrides):
        args = dict(defender_id="defender", hand_zone_id="hand", graveyard_zone_id="grave",
                    expected_state_revision=0, replacement_effects_checked=True,
                    no_replacement_applies=True, zone_identities_verified=True)
        args.update(overrides)
        return declare_verified_sabaki_z(flow or self.flow, state or self.state,
                                         candidate or self.candidate, **args)

    def test_verified_crest_is_discarded_and_declared(self):
        result = self.declare()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.flow.sabaki_z_declared_ability_ids, ("sabaki-1",))
        self.assertEqual(result.flow.discarded_from_hand_card_instance_ids, ("s1",))
        zones = {z.zone_id: z for z in result.game_state.zones}
        self.assertEqual(tuple(c.instance_id for c in zones["hand"].cards), ("other",))
        self.assertEqual(tuple(c.instance_id for c in zones["grave"].cards), ("s1",))
        next_flow, decision = result.flow.complete_sabaki_z_declaration_scan(
            scan_complete=True, sabaki_z_ability_ids=("sabaki-1",)
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(next_flow.phase, ShieldBreakPhase.RESOLVE_SHIELD_ABILITIES)
        self.assertEqual(next_flow.declared_shield_ability_ids, ("sabaki-1",))

    def test_rejects_non_crest(self):
        candidate = SabakiZCandidate("s1", "sabaki-1", True, False, True, True, False)
        result = self.declare(candidate=candidate)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_rejects_card_not_from_this_shield_break(self):
        candidate = SabakiZCandidate("other", "sabaki-1", True, True, True, True, True)
        result = self.declare(candidate=candidate)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_replacement_or_unknown_zone_fails_closed(self):
        for overrides in ({"replacement_effects_checked": False},
                          {"no_replacement_applies": False},
                          {"zone_identities_verified": False}):
            result = self.declare(**overrides)
            self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
            self.assertEqual(result.game_state, self.state)


    def test_multiple_crest_cards_are_declared_one_by_one_after_each_state_revision(self):
        state = GameState(
            (PlayerState("attacker"), PlayerState("defender")),
            (
                ZoneState("hand", (
                    CardInstance("s1", "crest-a", "defender"),
                    CardInstance("s2", "crest-b", "defender"),
                ), "defender", kind=ZoneKind.HAND),
                ZoneState("grave", (), "defender", kind=ZoneKind.GRAVEYARD),
            ), "attacker",
        )
        flow = ShieldBreakFlow(
            phase=ShieldBreakPhase.DECLARE_SABAKI_Z,
            shield_count_at_start=2, break_count=2,
            selected_shield_ids=("s1", "s2"),
        )
        first = declare_verified_sabaki_z(
            flow, state, SabakiZCandidate("s1", "sabaki-a", True, True, True, True, True),
            defender_id="defender", hand_zone_id="hand", graveyard_zone_id="grave",
            expected_state_revision=0, replacement_effects_checked=True,
            no_replacement_applies=True, zone_identities_verified=True,
        )
        self.assertEqual(first.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(first.game_state.revision, 1)
        second = declare_verified_sabaki_z(
            first.flow, first.game_state,
            SabakiZCandidate("s2", "sabaki-b", True, True, True, True, True),
            defender_id="defender", hand_zone_id="hand", graveyard_zone_id="grave",
            expected_state_revision=1, replacement_effects_checked=True,
            no_replacement_applies=True, zone_identities_verified=True,
        )
        self.assertEqual(second.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(second.flow.sabaki_z_declared_ability_ids, ("sabaki-a", "sabaki-b"))
        self.assertEqual(second.flow.discarded_from_hand_card_instance_ids, ("s1", "s2"))
        resolved, decision = second.flow.complete_sabaki_z_declaration_scan(
            scan_complete=True, sabaki_z_ability_ids=("sabaki-a", "sabaki-b")
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(resolved.declared_shield_ability_ids, ("sabaki-a", "sabaki-b"))
        zones = {z.zone_id: z for z in second.game_state.zones}
        self.assertEqual(tuple(c.instance_id for c in zones["hand"].cards), ())
        self.assertEqual(tuple(c.instance_id for c in zones["grave"].cards), ("s1", "s2"))

    def test_duplicate_sabaki_declaration_is_rejected_without_moving_again(self):
        first = self.declare()
        duplicate = self.declare(flow=first.flow, state=first.game_state)
        self.assertEqual(duplicate.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(duplicate.game_state, first.game_state)

    def test_wrong_phase_does_not_discard(self):
        wrong = ShieldBreakFlow(phase=ShieldBreakPhase.MOVE_SHIELDS)
        result = self.declare(flow=wrong)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)


if __name__ == "__main__":
    unittest.main()

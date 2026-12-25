import unittest

from duelmasters_ai.rules.shield_break import ShieldBreakFlow, ShieldBreakPhase
from duelmasters_ai.rules.shield_ability_declarations import (
    ShieldAbilityCandidate,
    ShieldAbilityKind,
    collect_broken_shield_ability_declarations,
    declare_verified_broken_shield_abilities,
    commit_collected_shield_ability_movement,
)
from duelmasters_ai.rules.status import DecisionStatus


class ShieldAbilityDeclarationTests(unittest.TestCase):
    def setUp(self):
        self.s_trigger = ShieldAbilityCandidate(
            "s1", "ability-st", ShieldAbilityKind.S_TRIGGER,
            True, True, True, True,
        )
        self.g_strike = ShieldAbilityCandidate(
            "s2", "ability-gs", ShieldAbilityKind.G_STRIKE,
            True, True, True, True,
        )
        self.s_back = ShieldAbilityCandidate(
            "s3", "ability-sb", ShieldAbilityKind.S_BACK,
            True, True, True, True,
        )

    def test_collects_all_three_declaration_kinds_simultaneously(self):
        result = collect_broken_shield_ability_declarations(
            selected_shield_instance_ids=("s1", "s2", "s3"),
            candidates=(self.s_trigger, self.g_strike, self.s_back),
            complete_card_scan_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(len(result.declared_ability_ids), 3)
        self.assertEqual(result.s_back_shield_instance_ids, ("s3",))
        self.assertEqual(len(set(result.declared_ability_ids)), 3)

    def test_nonmatching_shield_ability_is_not_declared(self):
        inactive = ShieldAbilityCandidate(
            "s1", "ability-st", ShieldAbilityKind.S_TRIGGER,
            True, True, False, False,
        )
        result = collect_broken_shield_ability_declarations(
            selected_shield_instance_ids=("s1",),
            candidates=(inactive,), complete_card_scan_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.declared_ability_ids, ())
        self.assertEqual(result.s_back_shield_instance_ids, ())

    def test_requires_full_scan_verified_text_conditions_and_public_reveal(self):
        incomplete = collect_broken_shield_ability_declarations(
            selected_shield_instance_ids=("s1",),
            candidates=(self.s_trigger,), complete_card_scan_verified=False,
        )
        self.assertEqual(incomplete.decision.status, DecisionStatus.UNKNOWN)
        unverified = ShieldAbilityCandidate(
            "s1", "ability-st", ShieldAbilityKind.S_TRIGGER,
            False, True, True, True,
        )
        self.assertEqual(collect_broken_shield_ability_declarations(
            selected_shield_instance_ids=("s1",),
            candidates=(unverified,), complete_card_scan_verified=True,
        ).decision.status, DecisionStatus.UNKNOWN)
        hidden = ShieldAbilityCandidate(
            "s1", "ability-st", ShieldAbilityKind.S_TRIGGER,
            True, True, True, False,
        )
        self.assertEqual(collect_broken_shield_ability_declarations(
            selected_shield_instance_ids=("s1",),
            candidates=(hidden,), complete_card_scan_verified=True,
        ).decision.status, DecisionStatus.UNKNOWN)

    def test_conflicting_declarations_from_one_physical_shield_stop(self):
        other = ShieldAbilityCandidate(
            "s1", "ability-gs", ShieldAbilityKind.G_STRIKE,
            True, True, True, True,
        )
        result = collect_broken_shield_ability_declarations(
            selected_shield_instance_ids=("s1",),
            candidates=(self.s_trigger, other), complete_card_scan_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_connects_verified_declarations_to_shield_break_flow(self):
        flow = ShieldBreakFlow(
            phase=ShieldBreakPhase.DECLARE_SHIELD_ABILITIES,
            shield_count_at_start=3, break_count=3,
            selected_shield_ids=("s1", "s2", "s3"),
        )
        result = declare_verified_broken_shield_abilities(
            flow, selected_shield_instance_ids=("s1", "s2", "s3"),
            candidates=(self.s_trigger, self.g_strike, self.s_back),
            complete_card_scan_verified=True,
        )
        self.assertEqual(result.collection.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.flow.phase, ShieldBreakPhase.MOVE_SHIELDS)
        self.assertEqual(result.flow.declared_shield_ability_ids,
                         result.collection.declared_ability_ids)
        self.assertEqual(result.collection.s_back_shield_instance_ids, ("s3",))

    def test_wrong_phase_or_mismatched_shield_list_does_not_advance(self):
        flow = ShieldBreakFlow(
            phase=ShieldBreakPhase.BREAK_SHIELDS,
            shield_count_at_start=1, break_count=1,
            selected_shield_ids=("s1",),
        )
        result = declare_verified_broken_shield_abilities(
            flow, selected_shield_instance_ids=("s1",),
            candidates=(self.s_trigger,), complete_card_scan_verified=True,
        )
        self.assertEqual(result.collection.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.flow, flow)


    def test_collected_s_back_declaration_drives_actual_graveyard_movement(self):
        from duelmasters_ai.game.state import (
            CardInstance, GameState, PlayerState, ZoneKind, ZoneState,
        )
        flow = ShieldBreakFlow(
            phase=ShieldBreakPhase.DECLARE_SHIELD_ABILITIES,
            shield_count_at_start=3, break_count=3,
            selected_shield_ids=("s1", "s2", "s3"),
        )
        declaration = declare_verified_broken_shield_abilities(
            flow, selected_shield_instance_ids=("s1", "s2", "s3"),
            candidates=(self.s_trigger, self.g_strike, self.s_back),
            complete_card_scan_verified=True,
        )
        state = GameState(
            (PlayerState("attacker"), PlayerState("defender")),
            (
                ZoneState("shields", (
                    CardInstance("s1", "card-st", "defender"),
                    CardInstance("s2", "card-gs", "defender"),
                    CardInstance("s3", "card-sb", "defender"),
                ), "defender", kind=ZoneKind.SHIELD),
                ZoneState("hand", (), "defender", kind=ZoneKind.HAND),
                ZoneState("grave", (), "defender", kind=ZoneKind.GRAVEYARD),
            ), "attacker",
        )
        next_flow, updated, decision = commit_collected_shield_ability_movement(
            declaration.flow, state, declaration.collection,
            defender_id="defender", shield_zone_id="shields",
            hand_zone_id="hand", graveyard_zone_id="grave",
            destination_by_shield=(("s1", "hand"), ("s2", "hand"), ("s3", "grave")),
            expected_state_revision=0, replacement_effects_checked=True,
            no_unresolved_replacement=True, zone_identities_checked=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(next_flow.phase, ShieldBreakPhase.DECLARE_SABAKI_Z)
        self.assertEqual(next_flow.discarded_from_hand_card_instance_ids, ("s3",))
        next_flow, scan_decision = next_flow.complete_sabaki_z_declaration_scan(
            scan_complete=True, sabaki_z_ability_ids=()
        )
        self.assertEqual(scan_decision.status, DecisionStatus.LEGAL)
        self.assertEqual(next_flow.phase, ShieldBreakPhase.RESOLVE_SHIELD_ABILITIES)
        zones = {z.zone_id: z for z in updated.zones}
        self.assertEqual(tuple(c.instance_id for c in zones["shields"].cards), ())
        self.assertEqual({c.instance_id for c in zones["hand"].cards}, {"s1", "s2"})
        self.assertEqual(tuple(c.instance_id for c in zones["grave"].cards), ("s3",))
        # The physical movement is Shield -> Graveyard, but 509.5c gives it
        # discard-from-hand event semantics for downstream trigger collection.
        self.assertNotIn("s1", next_flow.discarded_from_hand_card_instance_ids)
        self.assertNotIn("s2", next_flow.discarded_from_hand_card_instance_ids)


if __name__ == "__main__":
    unittest.main()

import unittest

from duelmasters_ai.rules.shield_break import (ShieldBreakFlow, ShieldBreakPhase, prepare_quaon_gerdo_shield_break)
from duelmasters_ai.rules.status import DecisionStatus


class ShieldBreakTests(unittest.TestCase):
    def test_direct_attack_when_no_shields(self):
        flow, decision = ShieldBreakFlow().check_direct_attack(
            attack_target_unchanged=True, defender_shield_count_verified=True,
            defender_shield_count=0)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, ShieldBreakPhase.DIRECT_ATTACK_WIN)

    def test_default_break_count_and_distinct_shields(self):
        flow, _ = ShieldBreakFlow().check_direct_attack(
            attack_target_unchanged=True, defender_shield_count_verified=True,
            defender_shield_count=3)
        flow, decision = flow.choose_breaker(
            breaker_abilities_verified=True, chosen_break_count=2,
            shield_ids=("s1", "s2"), shield_selection_verified=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, ShieldBreakPhase.PRE_BREAK_TRIGGERS)

    def test_direct_attack_rejects_truthy_non_boolean_and_bool_count(self):
        for target, verified, count in ((1, True, 0), (True, 1, 0), (True, True, True), (True, True, -1)):
            with self.subTest(target=target, verified=verified, count=count):
                flow = ShieldBreakFlow()
                unchanged, decision = flow.check_direct_attack(
                    attack_target_unchanged=target,
                    defender_shield_count_verified=verified,
                    defender_shield_count=count,
                )
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)

    def test_choose_breaker_rejects_malformed_count_and_shield_ids(self):
        flow, _ = ShieldBreakFlow().check_direct_attack(
            attack_target_unchanged=True, defender_shield_count_verified=True,
            defender_shield_count=2)
        for count, ids in ((True, ("s1",)), (1, ["s1"]), (1, ("",)), (1, (1,))):
            with self.subTest(count=count, ids=ids):
                unchanged, decision = flow.choose_breaker(
                    breaker_abilities_verified=True, chosen_break_count=count,
                    shield_ids=ids, shield_selection_verified=True)
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)

    def test_duplicate_shield_selection_rejected(self):
        flow, _ = ShieldBreakFlow().check_direct_attack(
            attack_target_unchanged=True, defender_shield_count_verified=True,
            defender_shield_count=3)
        unchanged, decision = flow.choose_breaker(
            breaker_abilities_verified=True, chosen_break_count=2,
            shield_ids=("s1", "s1"), shield_selection_verified=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, flow)

    def test_quaon_gerdo_world_breaker_selects_all_shields(self):
        flow, _ = ShieldBreakFlow().check_direct_attack(
            attack_target_unchanged=True, defender_shield_count_verified=True,
            defender_shield_count=5)
        flow, decision = flow.choose_quaon_gerdo_world_breaker(
            shield_ids=("s1", "s2", "s3", "s4", "s5"),
            shield_list_verified=True,
            world_breaker_text_verified=True,
            world_breaker_selected=True,
            competing_breaker_choice_resolved=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.break_count, 5)
        self.assertEqual(flow.selected_shield_ids, ("s1", "s2", "s3", "s4", "s5"))
        self.assertEqual(flow.phase, ShieldBreakPhase.PRE_BREAK_TRIGGERS)

    def test_quaon_gerdo_world_breaker_rejects_partial_shield_selection(self):
        flow, _ = ShieldBreakFlow().check_direct_attack(
            attack_target_unchanged=True, defender_shield_count_verified=True,
            defender_shield_count=5)
        unchanged, decision = flow.choose_quaon_gerdo_world_breaker(
            shield_ids=("s1", "s2", "s3"),
            shield_list_verified=True,
            world_breaker_text_verified=True,
            world_breaker_selected=True,
            competing_breaker_choice_resolved=True,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, flow)

    def test_quaon_gerdo_world_breaker_requires_competing_breaker_choice(self):
        flow, _ = ShieldBreakFlow().check_direct_attack(
            attack_target_unchanged=True, defender_shield_count_verified=True,
            defender_shield_count=2)
        unchanged, decision = flow.choose_quaon_gerdo_world_breaker(
            shield_ids=("s1", "s2"),
            shield_list_verified=True,
            world_breaker_text_verified=True,
            world_breaker_selected=True,
            competing_breaker_choice_resolved=False,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, flow)

    def test_quaon_gerdo_shield_break_preparation_selects_all_shields(self):
        flow, decision = prepare_quaon_gerdo_shield_break(
            attack_target_unchanged=True,
            defender_shield_ids=("s1", "s2", "s3", "s4"),
            shield_list_verified=True,
            world_breaker_text_verified=True,
            world_breaker_selected=True,
            competing_breaker_choice_resolved=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.break_count, 4)
        self.assertEqual(flow.selected_shield_ids, ("s1", "s2", "s3", "s4"))
        self.assertEqual(flow.phase, ShieldBreakPhase.PRE_BREAK_TRIGGERS)

    def test_quaon_gerdo_shield_break_preparation_zero_shields_is_direct_attack(self):
        flow, decision = prepare_quaon_gerdo_shield_break(
            attack_target_unchanged=True,
            defender_shield_ids=(),
            shield_list_verified=True,
            world_breaker_text_verified=True,
            world_breaker_selected=True,
            competing_breaker_choice_resolved=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, ShieldBreakPhase.DIRECT_ATTACK_WIN)

    def test_quaon_gerdo_shield_break_preparation_rejects_unknown_shield_list(self):
        flow, decision = prepare_quaon_gerdo_shield_break(
            attack_target_unchanged=True,
            defender_shield_ids=("s1", "s2"),
            shield_list_verified=False,
            world_breaker_text_verified=True,
            world_breaker_selected=True,
            competing_breaker_choice_resolved=True,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(flow.phase, ShieldBreakPhase.CHECK_DIRECT_ATTACK)

    def test_prebreak_triggers_resolve_before_break(self):
        flow, _ = ShieldBreakFlow().check_direct_attack(
            attack_target_unchanged=True, defender_shield_count_verified=True,
            defender_shield_count=2)
        flow, _ = flow.choose_breaker(
            breaker_abilities_verified=True, chosen_break_count=1,
            shield_ids=("s1",), shield_selection_verified=True)
        flow, _ = flow.collect_pre_break_triggers(detection_complete=True, count=1)
        unchanged, decision = flow.break_selected_shields(simultaneous_break_verified=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, flow)
        flow, _ = flow.resolve_pre_break_trigger(resolution_confirmed=True)
        self.assertEqual(flow.phase, ShieldBreakPhase.BREAK_SHIELDS)

    def test_prebreak_trigger_inputs_require_exact_types(self):
        flow, _ = ShieldBreakFlow().check_direct_attack(
            attack_target_unchanged=True, defender_shield_count_verified=True,
            defender_shield_count=1)
        flow, _ = flow.choose_breaker(
            breaker_abilities_verified=True, chosen_break_count=1,
            shield_ids=("s1",), shield_selection_verified=True)
        for detection_complete, count in ((1, 0), (True, True), (True, -1)):
            unchanged, decision = flow.collect_pre_break_triggers(
                detection_complete=detection_complete, count=count)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)

        resolving, _ = flow.collect_pre_break_triggers(
            detection_complete=True, count=1)
        for confirmed, newly_detected in ((1, 0), (True, True), (True, -1)):
            unchanged, decision = resolving.resolve_pre_break_trigger(
                resolution_confirmed=confirmed,
                newly_detected_count=newly_detected)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, resolving)

    def test_shield_window_rejects_truthy_flags_and_malformed_ability_ids(self):
        flow, _ = ShieldBreakFlow().check_direct_attack(
            attack_target_unchanged=True, defender_shield_count_verified=True,
            defender_shield_count=1)
        flow, _ = flow.choose_breaker(
            breaker_abilities_verified=True, chosen_break_count=1,
            shield_ids=("s1",), shield_selection_verified=True)
        flow, _ = flow.collect_pre_break_triggers(detection_complete=True, count=0)
        for value in (1, "yes", None):
            unchanged, decision = flow.break_selected_shields(
                simultaneous_break_verified=value)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)
        flow, _ = flow.break_selected_shields(simultaneous_break_verified=True)
        for declarations, move_ids, ids in (
            (1, True, ("st",)), (True, 1, ("st",)),
            (True, True, ["st"]), (True, True, ("",)),
            (True, True, (1,)),
        ):
            unchanged, decision = flow.declare_shield_abilities(
                ids, declarations_verified=declarations,
                shield_move_ids_verified=move_ids)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)
        flow, _ = flow.declare_shield_abilities(
            ("st",), declarations_verified=True, shield_move_ids_verified=True)
        for value in (1, "yes", None):
            unchanged, decision = flow.move_shields_to_hand(
                all_unreplaced_shields_moved=value)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)
        flow, _ = flow.move_shields_to_hand(all_unreplaced_shields_moved=True)
        flow, _ = flow.complete_sabaki_z_declaration_scan(
            scan_complete=True, sabaki_z_ability_ids=())
        for value in (1, "yes", None):
            unchanged, decision = flow.resolve_shield_ability(
                "st", resolution_confirmed=value)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)

    def test_declared_abilities_then_move_then_resolve(self):
        flow, _ = ShieldBreakFlow().check_direct_attack(
            attack_target_unchanged=True, defender_shield_count_verified=True,
            defender_shield_count=1)
        flow, _ = flow.choose_breaker(
            breaker_abilities_verified=True, chosen_break_count=1,
            shield_ids=("s1",), shield_selection_verified=True)
        flow, _ = flow.collect_pre_break_triggers(detection_complete=True, count=0)
        flow, _ = flow.break_selected_shields(simultaneous_break_verified=True)
        flow, _ = flow.declare_shield_abilities(
            ("st", "gs"), declarations_verified=True, shield_move_ids_verified=True)
        flow, _ = flow.move_shields_to_hand(all_unreplaced_shields_moved=True)
        self.assertEqual(flow.phase, ShieldBreakPhase.DECLARE_SABAKI_Z)
        flow, _ = flow.complete_sabaki_z_declaration_scan(
            scan_complete=True, sabaki_z_ability_ids=()
        )
        self.assertEqual(flow.phase, ShieldBreakPhase.RESOLVE_SHIELD_ABILITIES)
        flow, _ = flow.resolve_shield_ability("gs", resolution_confirmed=True)
        flow, _ = flow.resolve_shield_ability("st", resolution_confirmed=True)
        self.assertEqual(flow.phase, ShieldBreakPhase.COMPLETE)

    def test_sabaki_z_candidate_blocks_resolution_until_dedicated_discard_exists(self):
        flow = ShieldBreakFlow(
            phase=ShieldBreakPhase.DECLARE_SABAKI_Z,
            shield_count_at_start=1, break_count=1,
            selected_shield_ids=("s1",),
        )
        unchanged, decision = flow.complete_sabaki_z_declaration_scan(
            scan_complete=True, sabaki_z_ability_ids=("sabaki-z-card",)
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, flow)

    def test_attack_target_change_stops_direct_attack_pipeline(self):
        flow, decision = ShieldBreakFlow().check_direct_attack(
            attack_target_unchanged=False, defender_shield_count_verified=True,
            defender_shield_count=2)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(flow.phase, ShieldBreakPhase.CHECK_DIRECT_ATTACK)


if __name__ == "__main__":
    unittest.main()


class ShieldBreakStateIntegrationTests(unittest.TestCase):
    def test_flow_commits_actual_shield_movement_and_then_resolves_declared_abilities(self):
        from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
        from duelmasters_ai.rules.shield_break import commit_verified_broken_shield_movement

        state = GameState(
            (PlayerState("attacker"), PlayerState("defender")),
            (
                ZoneState("shields", (CardInstance("s1", "st", "defender"),), "defender", kind=ZoneKind.SHIELD),
                ZoneState("hand", (), "defender", kind=ZoneKind.HAND),
                ZoneState("grave", (), "defender", kind=ZoneKind.GRAVEYARD),
            ), "attacker",
        )
        flow, decision = prepare_quaon_gerdo_shield_break(
            attack_target_unchanged=True, defender_shield_ids=("s1",),
            shield_list_verified=True, world_breaker_text_verified=True,
            world_breaker_selected=True, competing_breaker_choice_resolved=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        flow, _ = flow.collect_pre_break_triggers(detection_complete=True, count=0)
        flow, _ = flow.break_selected_shields(simultaneous_break_verified=True)
        flow, _ = flow.declare_shield_abilities(
            ("st-ability",), declarations_verified=True, shield_move_ids_verified=True
        )
        flow, updated, decision = commit_verified_broken_shield_movement(
            flow, state, defender_id="defender", shield_zone_id="shields",
            hand_zone_id="hand", graveyard_zone_id="grave",
            destination_by_shield=(("s1", "hand"),),
            s_back_shield_instance_ids=(), s_back_declarations_verified=True,
            expected_state_revision=0, declarations_complete=True,
            replacement_effects_checked=True, no_unresolved_replacement=True,
            zone_identities_checked=True, sabaki_z_ids=(),
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, ShieldBreakPhase.DECLARE_SABAKI_Z)
        self.assertEqual(flow.declared_shield_ability_ids, ("st-ability",))
        self.assertEqual(flow.resolved_shield_ability_ids, ())
        unchanged, blocked = flow.complete_sabaki_z_declaration_scan(
            scan_complete=False, sabaki_z_ability_ids=()
        )
        self.assertEqual(blocked.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, flow)
        flow, sabaki_scan = flow.complete_sabaki_z_declaration_scan(
            scan_complete=True, sabaki_z_ability_ids=()
        )
        self.assertEqual(sabaki_scan.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, ShieldBreakPhase.RESOLVE_SHIELD_ABILITIES)
        flow, resolution = flow.resolve_shield_ability(
            "st-ability", resolution_confirmed=True
        )
        self.assertEqual(resolution.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.resolved_shield_ability_ids, ("st-ability",))
        zones = {z.zone_id: z for z in updated.zones}
        self.assertEqual(tuple(c.instance_id for c in zones["shields"].cards), ())
        self.assertEqual(tuple(c.instance_id for c in zones["hand"].cards), ("s1",))

    def test_flow_does_not_advance_when_actual_shield_move_fails(self):
        from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
        from duelmasters_ai.rules.shield_break import commit_verified_broken_shield_movement

        state = GameState(
            (PlayerState("attacker"), PlayerState("defender")),
            (
                ZoneState("shields", (CardInstance("s1", "st", "defender"),), "defender", kind=ZoneKind.SHIELD),
                ZoneState("hand", (), "defender", kind=ZoneKind.HAND),
                ZoneState("grave", (), "defender", kind=ZoneKind.GRAVEYARD),
            ), "attacker",
        )
        flow, _ = prepare_quaon_gerdo_shield_break(
            attack_target_unchanged=True, defender_shield_ids=("s1",),
            shield_list_verified=True, world_breaker_text_verified=True,
            world_breaker_selected=True, competing_breaker_choice_resolved=True,
        )
        flow, _ = flow.collect_pre_break_triggers(detection_complete=True, count=0)
        flow, _ = flow.break_selected_shields(simultaneous_break_verified=True)
        flow, _ = flow.declare_shield_abilities(
            (), declarations_verified=True, shield_move_ids_verified=True
        )
        unchanged, unchanged_state, decision = commit_verified_broken_shield_movement(
            flow, state, defender_id="defender", shield_zone_id="shields",
            hand_zone_id="hand", graveyard_zone_id="grave",
            destination_by_shield=(), s_back_shield_instance_ids=(),
            s_back_declarations_verified=True, expected_state_revision=0,
            declarations_complete=True, replacement_effects_checked=False,
            no_unresolved_replacement=False, zone_identities_checked=True,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, flow)
        self.assertEqual(unchanged_state, state)

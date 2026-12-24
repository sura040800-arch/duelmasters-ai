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
        flow, _ = flow.move_shields_to_hand(all_unreplaced_shields_moved=True,
                                            sabaki_z_ids=("sz",))
        self.assertEqual(flow.phase, ShieldBreakPhase.RESOLVE_SHIELD_ABILITIES)
        flow, _ = flow.resolve_shield_ability("gs", resolution_confirmed=True)
        flow, _ = flow.resolve_shield_ability("st", resolution_confirmed=True)
        flow, _ = flow.resolve_shield_ability("sz", resolution_confirmed=True)
        self.assertEqual(flow.phase, ShieldBreakPhase.COMPLETE)

    def test_attack_target_change_stops_direct_attack_pipeline(self):
        flow, decision = ShieldBreakFlow().check_direct_attack(
            attack_target_unchanged=False, defender_shield_count_verified=True,
            defender_shield_count=2)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(flow.phase, ShieldBreakPhase.CHECK_DIRECT_ATTACK)


if __name__ == "__main__":
    unittest.main()

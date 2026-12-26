import unittest

from duelmasters_ai.game.card_definition import AbilityDefinition, AbilityKind
from duelmasters_ai.rules.shield_break import ShieldBreakFlow, ShieldBreakPhase
from duelmasters_ai.rules.shield_break_triggers import (
    PreShieldBreakTriggerCandidate,
    collect_pre_shield_break_triggers,
    collect_pre_shield_break_triggers_into_flow,
    resolve_verified_pre_shield_break_trigger,
)
from duelmasters_ai.rules.status import DecisionStatus
from duelmasters_ai.rules.triggers import PendingTrigger, TriggerQueue, TriggerStatus


class PreShieldBreakTriggerTests(unittest.TestCase):
    def setUp(self):
        self.ability = AbilityDefinition(
            "before-break", "face", AbilityKind.TRIGGERED,
            "このクリーチャーがシールドをブレイクする前に、カードを1枚引く。",
        )
        self.candidate = PreShieldBreakTriggerCandidate(
            self.ability, "attacker-element", "turn-player", 0,
            True, True, True,
        )

    def collect(self, **overrides):
        args = dict(
            queue=TriggerQueue(), event_id="attack-1",
            candidates=(self.candidate,), candidate_scan_complete=True,
            turn_player_id="turn-player", non_turn_player_id="non-turn-player",
        )
        args.update(overrides)
        return collect_pre_shield_break_triggers(**args)

    def test_collects_verified_trigger_into_queue(self):
        result = self.collect()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(len(result.added_trigger_ids), 1)
        trigger = result.queue.triggers[0]
        self.assertEqual(trigger.controller_id, "turn-player")
        self.assertEqual(trigger.source_card_id, "attacker-element")

    def test_supports_each_break_occurrences_without_collapsing_them(self):
        second = PreShieldBreakTriggerCandidate(
            self.ability, "attacker-element", "turn-player", 1, True, True, True
        )
        result = self.collect(candidates=(self.candidate, second))
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(len(result.added_trigger_ids), 2)
        self.assertNotEqual(*result.added_trigger_ids)

    def test_unmatched_or_inactive_ability_does_not_trigger(self):
        inactive = PreShieldBreakTriggerCandidate(
            self.ability, "attacker-element", "turn-player", 0, False, True, True
        )
        unmatched = PreShieldBreakTriggerCandidate(
            self.ability, "other-element", "non-turn-player", 0, True, True, False
        )
        result = self.collect(candidates=(inactive, unmatched))
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.added_trigger_ids, ())

    def test_incomplete_scan_and_unverified_timing_fail_closed(self):
        incomplete = self.collect(candidate_scan_complete=False)
        self.assertEqual(incomplete.decision.status, DecisionStatus.UNKNOWN)
        unverified = self.collect(candidates=(
            PreShieldBreakTriggerCandidate(
                self.ability, "attacker-element", "turn-player", 0, True, False, True
            ),
        ))
        self.assertEqual(unverified.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unverified.queue, TriggerQueue())

    def test_non_triggered_ability_and_duplicate_occurrence_are_rejected(self):
        static = AbilityDefinition("static", "face", AbilityKind.STATIC, "常在型能力")
        bad = PreShieldBreakTriggerCandidate(static, "source", "turn-player", 0, True, True, True)
        self.assertEqual(self.collect(candidates=(bad,)).decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(self.collect(candidates=(self.candidate, self.candidate)).decision.status,
                         DecisionStatus.UNKNOWN)

    def test_connects_collection_count_to_shield_break_flow(self):
        flow = ShieldBreakFlow(
            phase=ShieldBreakPhase.PRE_BREAK_TRIGGERS,
            shield_count_at_start=2, break_count=2,
            selected_shield_ids=("s1", "s2"),
        )
        result = collect_pre_shield_break_triggers_into_flow(
            flow, queue=TriggerQueue(), event_id="attack-2",
            candidates=(self.candidate,), candidate_scan_complete=True,
            turn_player_id="turn-player", non_turn_player_id="non-turn-player",
        )
        self.assertEqual(result.collection.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.flow.phase, ShieldBreakPhase.PRE_BREAK_TRIGGERS)
        self.assertEqual(result.flow.pre_break_trigger_count, 1)
        empty = collect_pre_shield_break_triggers_into_flow(
            flow, queue=TriggerQueue(), event_id="attack-3",
            candidates=(), candidate_scan_complete=True,
            turn_player_id="turn-player", non_turn_player_id="non-turn-player",
        )
        self.assertEqual(empty.flow.phase, ShieldBreakPhase.BREAK_SHIELDS)
        self.assertEqual(empty.flow.pre_break_trigger_count, 0)


    def test_resolves_prebreak_triggers_in_turn_player_order(self):
        flow = ShieldBreakFlow(
            phase=ShieldBreakPhase.PRE_BREAK_TRIGGERS,
            shield_count_at_start=2, break_count=2,
            selected_shield_ids=("s1", "s2"),
            pre_break_trigger_count=2, pre_break_resolved=0,
        )
        queue = TriggerQueue((
            PendingTrigger("active", "turn-player", "active-source", "509.4"),
            PendingTrigger("nonactive", "non-turn-player", "nonactive-source", "509.4"),
        ))
        unchanged_flow, unchanged_queue, denied = resolve_verified_pre_shield_break_trigger(
            flow, queue, trigger_id="nonactive",
            declaring_player_id="non-turn-player",
            turn_player_id="turn-player", non_turn_player_id="non-turn-player",
            effect_resolution_confirmed=True,
        )
        self.assertEqual(denied.status, DecisionStatus.ILLEGAL)
        self.assertEqual(unchanged_flow, flow)
        self.assertEqual(unchanged_queue, queue)

        next_flow, next_queue, decision = resolve_verified_pre_shield_break_trigger(
            flow, queue, trigger_id="active",
            declaring_player_id="turn-player",
            turn_player_id="turn-player", non_turn_player_id="non-turn-player",
            effect_resolution_confirmed=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(next_flow.pre_break_resolved, 1)
        active = next(x for x in next_queue.triggers if x.trigger_id == "active")
        self.assertEqual(active.status, TriggerStatus.RESOLVED)
        self.assertEqual(next_flow.phase, ShieldBreakPhase.PRE_BREAK_TRIGGERS)

    def test_no_declared_shield_abilities_completes_without_stuck_resolution_phase(self):
        flow = ShieldBreakFlow(
            phase=ShieldBreakPhase.DECLARE_SABAKI_Z,
            shield_count_at_start=1, break_count=1,
            selected_shield_ids=("s1",),
        )
        next_flow, decision = flow.complete_sabaki_z_declaration_scan(
            scan_complete=True, sabaki_z_ability_ids=()
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(next_flow.phase, ShieldBreakPhase.COMPLETE)
        self.assertEqual(next_flow.declared_shield_ability_ids, ())
        self.assertEqual(next_flow.resolved_shield_ability_ids, ())

    def test_prebreak_resolution_requires_confirmed_effect_completion(self):
        flow = ShieldBreakFlow(
            phase=ShieldBreakPhase.PRE_BREAK_TRIGGERS,
            shield_count_at_start=1, break_count=1,
            selected_shield_ids=("s1",), pre_break_trigger_count=1,
        )
        queue = TriggerQueue((
            PendingTrigger("active", "turn-player", "source", "509.4"),
        ))
        unchanged_flow, unchanged_queue, decision = resolve_verified_pre_shield_break_trigger(
            flow, queue, trigger_id="active",
            declaring_player_id="turn-player",
            turn_player_id="turn-player", non_turn_player_id="non-turn-player",
            effect_resolution_confirmed=False,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged_flow, flow)
        self.assertEqual(unchanged_queue, queue)


if __name__ == "__main__":
    unittest.main()

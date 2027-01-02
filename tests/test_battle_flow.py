import unittest

import duelmasters_ai.rules.battle_flow as battle_flow_module
from duelmasters_ai.rules.battle_flow import (
    BattleFlow, BattleParticipantStatus, BattlePhase,
)
from duelmasters_ai.rules.status import DecisionStatus


class BattleFlowTests(unittest.TestCase):
    def test_flow_is_explicitly_non_authoritative_for_live_game_legality(self):
        self.assertIn("non-authoritative sequencing adapter", battle_flow_module.__doc__)
        self.assertIn("cannot authorize live-game legality", battle_flow_module.__doc__)
        self.assertIn("integration-owned, state/event-bound evidence issuer", battle_flow_module.__doc__)

    def start(self):
        flow = BattleFlow(attacker_id="attacker", defender_id="defender")
        flow, decision = flow.submit_before_battle_triggers(all_resolved=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        flow, decision = flow.confirm_participants_remain(
            attacker_status=BattleParticipantStatus.PRESENT_IN_BATTLE_ZONE,
            defender_status=BattleParticipantStatus.PRESENT_IN_BATTLE_ZONE,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        return flow

    def compared(self, attacker_power=5000, defender_power=4000):
        # Downstream trigger-order tests seed a non-authoritative immutable
        # phase fixture. This fixture cannot authorize a live battle or GameState.
        return BattleFlow(
            BattlePhase.LOSER_DESTRUCTION, "attacker", "defender",
            "attacker" if attacker_power > defender_power else
            "defender" if defender_power > attacker_power else None,
            "defender" if attacker_power > defender_power else
            "attacker" if defender_power > attacker_power else None,
            attacker_power == defender_power,
        )

    def through_result_triggers(self, flow):
        flow, decision = flow.submit_loser_destruction(
            destruction_and_replacements_checked=True,
            loser_destroyed_or_replacement_applied=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        flow, decision = flow.collect_result_triggers(detection_complete=True, count=1)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        flow, decision = flow.resolve_result_trigger(resolution_confirmed=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        return flow

    def test_before_battle_requires_two_distinct_nonempty_participant_ids(self):
        for flow in (
            BattleFlow(),
            BattleFlow(attacker_id="attacker", defender_id=""),
            BattleFlow(attacker_id="", defender_id="defender"),
            BattleFlow(attacker_id="same", defender_id="same"),
            BattleFlow(attacker_id=1, defender_id="defender"),
        ):
            unchanged, decision = flow.submit_before_battle_triggers(all_resolved=True)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)

        valid = BattleFlow(attacker_id="attacker", defender_id="defender")
        advanced, decision = valid.submit_before_battle_triggers(all_resolved=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(advanced.phase, BattlePhase.CHECK_PARTICIPATION)
        self.assertEqual(advanced.attacker_id, "attacker")
        self.assertEqual(advanced.defender_id, "defender")

    def test_battle_requires_before_battle_triggers(self):
        flow = BattleFlow()
        next_flow, decision = flow.compare_power(
            "a", "b", power_values_verified=True, attacker_power=5,
            defender_power=4, battle_result_modifiers_checked=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)

    def test_caller_power_values_never_declare_a_battle_winner(self):
        flow = self.start()
        for attacker_power, defender_power in ((9000, 1000), (1000, 9000), (4000, 4000)):
            unchanged, decision = flow.compare_power(
                "attacker", "defender", power_values_verified=True,
                attacker_power=attacker_power, defender_power=defender_power,
                battle_result_modifiers_checked=True)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)
            self.assertIsNone(unchanged.winner_id)
            self.assertIsNone(unchanged.loser_id)
            self.assertFalse(unchanged.both_lost)

    def test_unverified_power_or_modifiers_stops(self):
        flow = self.start()
        next_flow, decision = flow.compare_power(
            "a", "b", power_values_verified=False, attacker_power=5,
            defender_power=4, battle_result_modifiers_checked=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)

    def test_power_comparison_rejects_participant_identity_mismatch(self):
        flow = BattleFlow(attacker_id="attacker", defender_id="defender")
        flow, _ = flow.submit_before_battle_triggers(all_resolved=True)
        unchanged, decision = flow.compare_power(
            "other-attacker", "other-defender", power_values_verified=True,
            attacker_power=5000, defender_power=4000,
            battle_result_modifiers_checked=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(unchanged, flow)

    def test_matching_participant_ids_do_not_replace_trusted_power_evidence(self):
        flow = BattleFlow(attacker_id="attacker", defender_id="defender")
        flow, _ = flow.submit_before_battle_triggers(all_resolved=True)
        flow, _ = flow.confirm_participants_remain(
            attacker_status=BattleParticipantStatus.PRESENT_IN_BATTLE_ZONE,
            defender_status=BattleParticipantStatus.PRESENT_IN_BATTLE_ZONE,
        )
        unchanged, decision = flow.compare_power(
            "attacker", "defender", power_values_verified=True,
            attacker_power=5000, defender_power=4000,
            battle_result_modifiers_checked=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(unchanged, flow)
        self.assertIsNone(unchanged.winner_id)

    def test_destroyed_loser_and_result_triggers_before_battle_end(self):
        flow = self.through_result_triggers(self.compared())
        self.assertEqual(flow.phase, BattlePhase.BATTLE_END)

    def test_unchecked_destruction_stops(self):
        flow = self.compared()
        next_flow, decision = flow.submit_loser_destruction(
            destruction_and_replacements_checked=False,
            loser_destroyed_or_replacement_applied=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)

    def test_after_battle_triggers_follow_battle_end(self):
        flow = self.through_result_triggers(self.compared())
        flow, decision = flow.end_battle(battle_end_effects_checked=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, BattlePhase.AFTER_BATTLE_TRIGGERS)
        flow, decision = flow.collect_after_battle_triggers(detection_complete=True, count=1)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        flow, decision = flow.resolve_after_battle_trigger(resolution_confirmed=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, BattlePhase.COMPLETE)

    def test_result_trigger_collection_cannot_reset_pending_count(self):
        flow, decision = self.compared().submit_loser_destruction(
            destruction_and_replacements_checked=True,
            loser_destroyed_or_replacement_applied=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        flow, decision = flow.collect_result_triggers(detection_complete=True, count=2)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        next_flow, decision = flow.collect_result_triggers(detection_complete=True, count=0)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)

    def test_after_battle_trigger_collection_cannot_reset_pending_count(self):
        flow = self.through_result_triggers(self.compared())
        flow, decision = flow.end_battle(battle_end_effects_checked=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        flow, decision = flow.collect_after_battle_triggers(
            detection_complete=True, count=2)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        next_flow, decision = flow.collect_after_battle_triggers(
            detection_complete=True, count=0)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)

    def test_battle_cannot_end_before_result_triggers_resolve(self):
        flow = self.compared()
        flow, _ = flow.submit_loser_destruction(
            destruction_and_replacements_checked=True,
            loser_destroyed_or_replacement_applied=True)
        next_flow, decision = flow.end_battle(battle_end_effects_checked=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)


    def test_truthy_non_boolean_before_battle_evidence_fails_closed(self):
        flow = BattleFlow(attacker_id="attacker", defender_id="defender")
        for value in (1, "yes", None, False):
            unchanged, decision = flow.submit_before_battle_triggers(all_resolved=value)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)
        advanced, decision = flow.submit_before_battle_triggers(all_resolved=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(advanced.phase, BattlePhase.CHECK_PARTICIPATION)
        checked, decision = advanced.confirm_participants_remain(
            attacker_status=BattleParticipantStatus.PRESENT_IN_BATTLE_ZONE,
            defender_status=BattleParticipantStatus.PRESENT_IN_BATTLE_ZONE,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(checked.phase, BattlePhase.POWER_COMPARISON)

    def test_115_3a_removed_participant_skips_power_comparison(self):
        flow = BattleFlow(attacker_id="attacker", defender_id="defender")
        flow, _ = flow.submit_before_battle_triggers(all_resolved=True)
        for attacker, defender in (
            (BattleParticipantStatus.REMOVED_OR_EXCLUDED,
             BattleParticipantStatus.PRESENT_IN_BATTLE_ZONE),
            (BattleParticipantStatus.PRESENT_IN_BATTLE_ZONE,
             BattleParticipantStatus.REMOVED_OR_EXCLUDED),
            (BattleParticipantStatus.REMOVED_OR_EXCLUDED,
             BattleParticipantStatus.REMOVED_OR_EXCLUDED),
        ):
            ended, decision = flow.confirm_participants_remain(
                attacker_status=attacker, defender_status=defender)
            self.assertEqual(decision.status, DecisionStatus.LEGAL)
            self.assertEqual(ended.phase, BattlePhase.BATTLE_NOT_PERFORMED)
            unchanged, blocked = ended.compare_power(
                "attacker", "defender", power_values_verified=True,
                attacker_power=9000, defender_power=1000,
                battle_result_modifiers_checked=True)
            self.assertEqual(blocked.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, ended)

    def test_115_3a_unknown_or_untyped_participation_preserves_flow(self):
        flow = BattleFlow(attacker_id="attacker", defender_id="defender")
        flow, _ = flow.submit_before_battle_triggers(all_resolved=True)
        for attacker, defender in (
            (BattleParticipantStatus.UNKNOWN, BattleParticipantStatus.PRESENT_IN_BATTLE_ZONE),
            (True, BattleParticipantStatus.PRESENT_IN_BATTLE_ZONE),
            (BattleParticipantStatus.PRESENT_IN_BATTLE_ZONE, "present"),
        ):
            unchanged, decision = flow.confirm_participants_remain(
                attacker_status=attacker, defender_status=defender)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)

    def test_115_3a_both_present_allows_sequence_to_power_comparison(self):
        flow = BattleFlow(attacker_id="attacker", defender_id="defender")
        flow, _ = flow.submit_before_battle_triggers(all_resolved=True)
        next_flow, decision = flow.confirm_participants_remain(
            attacker_status=BattleParticipantStatus.PRESENT_IN_BATTLE_ZONE,
            defender_status=BattleParticipantStatus.PRESENT_IN_BATTLE_ZONE)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(next_flow.phase, BattlePhase.POWER_COMPARISON)

    def test_malformed_power_evidence_and_values_fail_closed(self):
        flow = self.start()
        for verified, modifiers, attacker_power, defender_power in (
            (1, True, 5000, 4000), (True, "yes", 5000, 4000),
            (True, True, True, 4000), (True, True, 5000, False),
        ):
            unchanged, decision = flow.compare_power(
                "attacker", "defender", power_values_verified=verified,
                attacker_power=attacker_power, defender_power=defender_power,
                battle_result_modifiers_checked=modifiers)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)

    def test_non_boolean_battle_resolution_evidence_fails_closed(self):
        flow = self.compared()
        for kwargs in (
            {"destruction_and_replacements_checked": 1,
             "loser_destroyed_or_replacement_applied": True},
            {"destruction_and_replacements_checked": True,
             "loser_destroyed_or_replacement_applied": "yes"},
        ):
            unchanged, decision = flow.submit_loser_destruction(**kwargs)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)

        flow, _ = flow.submit_loser_destruction(
            destruction_and_replacements_checked=True,
            loser_destroyed_or_replacement_applied=True)
        for count, detected in ((True, True), (-1, True), (1, 1)):
            unchanged, decision = flow.collect_result_triggers(
                detection_complete=detected, count=count)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)

    def test_non_boolean_trigger_resolution_and_battle_end_evidence_fails_closed(self):
        flow = self.compared()
        flow, _ = flow.submit_loser_destruction(
            destruction_and_replacements_checked=True,
            loser_destroyed_or_replacement_applied=True)
        flow, _ = flow.collect_result_triggers(detection_complete=True, count=1)
        for value in (1, "yes", None, False):
            unchanged, decision = flow.resolve_result_trigger(resolution_confirmed=value)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)
        flow, _ = flow.resolve_result_trigger(resolution_confirmed=True)
        for value in (1, "yes", None, False):
            unchanged, decision = flow.end_battle(battle_end_effects_checked=value)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)
        flow, _ = flow.end_battle(battle_end_effects_checked=True)
        for count, detected in ((True, True), (-1, True), (1, 1)):
            unchanged, decision = flow.collect_after_battle_triggers(
                detection_complete=detected, count=count)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)
        flow, _ = flow.collect_after_battle_triggers(detection_complete=True, count=1)
        for value in (1, "yes", None, False):
            unchanged, decision = flow.resolve_after_battle_trigger(resolution_confirmed=value)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)


if __name__ == "__main__":
    unittest.main()

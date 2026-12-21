import unittest

from duelmasters_ai.rules.battle_flow import BattleFlow, BattlePhase
from duelmasters_ai.rules.status import DecisionStatus


class BattleFlowTests(unittest.TestCase):
    def start(self):
        flow = BattleFlow()
        flow, decision = flow.submit_before_battle_triggers(all_resolved=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        return flow

    def compared(self, attacker_power=5000, defender_power=4000):
        flow = self.start()
        flow, decision = flow.compare_power(
            "attacker", "defender", power_values_verified=True,
            attacker_power=attacker_power, defender_power=defender_power,
            battle_result_modifiers_checked=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        return flow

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

    def test_battle_requires_before_battle_triggers(self):
        flow = BattleFlow()
        next_flow, decision = flow.compare_power(
            "a", "b", power_values_verified=True, attacker_power=5,
            defender_power=4, battle_result_modifiers_checked=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)

    def test_higher_power_wins(self):
        flow = self.compared()
        self.assertEqual(flow.winner_id, "attacker")
        self.assertEqual(flow.loser_id, "defender")

    def test_equal_power_means_both_lose_battle(self):
        flow = self.compared(4000, 4000)
        self.assertIsNone(flow.winner_id)
        self.assertIsNone(flow.loser_id)
        self.assertTrue(flow.both_lost)

    def test_unverified_power_or_modifiers_stops(self):
        flow = self.start()
        next_flow, decision = flow.compare_power(
            "a", "b", power_values_verified=False, attacker_power=5,
            defender_power=4, battle_result_modifiers_checked=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)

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


if __name__ == "__main__":
    unittest.main()

import unittest

from duelmasters_ai.rules.battle_flow import (
    BattleFlow, BattlePhase, TriggeredBattleAbility, order_battle_triggers,
)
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

    def test_turn_player_triggers_precede_non_turn_player_preserving_each_order(self):
        pending = (
            TriggeredBattleAbility("defender-first", "p2"),
            TriggeredBattleAbility("attacker-first", "p1"),
            TriggeredBattleAbility("defender-second", "p2"),
            TriggeredBattleAbility("attacker-second", "p1"),
        )
        ordered, decision = order_battle_triggers(
            pending, turn_player_id="p1", non_turn_player_id="p2")
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(tuple(x.ability_event_id for x in ordered), (
            "attacker-first", "attacker-second", "defender-first", "defender-second"))

    def test_trigger_order_is_deterministic_on_replay(self):
        pending = (
            TriggeredBattleAbility("b", "p2"),
            TriggeredBattleAbility("a", "p1"),
            TriggeredBattleAbility("c", "p2"),
        )
        first = order_battle_triggers(pending, turn_player_id="p1", non_turn_player_id="p2")
        second = order_battle_triggers(pending, turn_player_id="p1", non_turn_player_id="p2")
        self.assertEqual(first, second)
        self.assertEqual(pending[0].ability_event_id, "b")

    def test_invalid_or_duplicate_trigger_identity_is_unknown_without_mutation(self):
        pending = (
            TriggeredBattleAbility("same", "p2"),
            TriggeredBattleAbility("same", "p1"),
        )
        ordered, decision = order_battle_triggers(
            pending, turn_player_id="p1", non_turn_player_id="p2")
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(ordered, pending)

    def test_unknown_controller_is_rejected_without_mutation(self):
        pending = (TriggeredBattleAbility("event", "outsider"),)
        ordered, decision = order_battle_triggers(
            pending, turn_player_id="p1", non_turn_player_id="p2")
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(ordered, pending)


    def test_battle_rejects_boolean_or_non_integer_power_without_advancing(self):
        flow = self.start()
        invalid_pairs = ((True, 4000), (5000, False), (5000.0, 4000), ("5000", 4000))
        for attacker_power, defender_power in invalid_pairs:
            with self.subTest(attacker_power=attacker_power, defender_power=defender_power):
                unchanged, decision = flow.compare_power(
                    "attacker", "defender", power_values_verified=True,
                    attacker_power=attacker_power, defender_power=defender_power,
                    battle_result_modifiers_checked=True)
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)

    def test_battle_rejects_non_boolean_acknowledgements(self):
        flow = BattleFlow()
        for value in (1, "yes", None):
            with self.subTest(value=value):
                unchanged, decision = flow.submit_before_battle_triggers(all_resolved=value)
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)

    def test_trigger_counts_require_non_boolean_nonnegative_integers(self):
        flow = self.compared()
        flow, decision = flow.submit_loser_destruction(
            destruction_and_replacements_checked=True,
            loser_destroyed_or_replacement_applied=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        for count in (True, 1.5, "1", -1):
            with self.subTest(count=count):
                unchanged, decision = flow.collect_result_triggers(
                    detection_complete=True, count=count)
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)


    def test_result_trigger_resolution_requires_exact_true(self):
        flow = self.compared()
        flow, _ = flow.submit_loser_destruction(
            destruction_and_replacements_checked=True,
            loser_destroyed_or_replacement_applied=True)
        flow, _ = flow.collect_result_triggers(detection_complete=True, count=1)
        for value in (1, "yes", None, False):
            with self.subTest(value=value):
                unchanged, decision = flow.resolve_result_trigger(resolution_confirmed=value)
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)
        advanced, decision = flow.resolve_result_trigger(resolution_confirmed=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(advanced.result_triggers_resolved, 1)

    def test_battle_end_requires_exact_true(self):
        flow = self.through_result_triggers(self.compared())
        for value in (1, "yes", None, False):
            with self.subTest(value=value):
                unchanged, decision = flow.end_battle(battle_end_effects_checked=value)
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)
        advanced, decision = flow.end_battle(battle_end_effects_checked=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(advanced.phase, BattlePhase.AFTER_BATTLE_TRIGGERS)

    def test_after_battle_trigger_resolution_requires_exact_true(self):
        flow = self.through_result_triggers(self.compared())
        flow, _ = flow.end_battle(battle_end_effects_checked=True)
        flow, _ = flow.collect_after_battle_triggers(detection_complete=True, count=1)
        for value in (1, "yes", None, False):
            with self.subTest(value=value):
                unchanged, decision = flow.resolve_after_battle_trigger(resolution_confirmed=value)
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)
        advanced, decision = flow.resolve_after_battle_trigger(resolution_confirmed=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(advanced.after_triggers_resolved, 1)


    def test_power_comparison_requires_exact_boolean_attestations(self):
        flow = self.start()
        invalid_pairs = (
            (1, True),
            ("yes", True),
            (True, 1),
            (True, "yes"),
            (None, True),
            (True, None),
        )
        for power_verified, modifiers_checked in invalid_pairs:
            with self.subTest(power_verified=power_verified,
                              modifiers_checked=modifiers_checked):
                unchanged, decision = flow.compare_power(
                    "attacker", "defender",
                    power_values_verified=power_verified,
                    attacker_power=5000,
                    defender_power=4000,
                    battle_result_modifiers_checked=modifiers_checked,
                )
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)


if __name__ == "__main__":
    unittest.main()

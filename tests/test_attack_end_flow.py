import unittest

from duelmasters_ai.rules.attack_end_flow import AttackEndFlow, AttackEndPhase, SOURCE
from duelmasters_ai.rules.status import DecisionStatus


class AttackEndFlowTests(unittest.TestCase):
    def test_source_tracks_current_official_rules_version(self):
        self.assertIn("Ver.1.55", SOURCE)
        self.assertIn("510.1-510.2", SOURCE)

    def test_turn_player_triggers_resolve_before_non_turn_player(self):
        flow = AttackEndFlow()
        flow, result = flow.collect_triggers(("t1",), ("n1",), detection_complete=True)
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        flow, result = flow.start_effect("t1")
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        flow, _ = flow.finish_effect("t1", resolution_confirmed=True)
        self.assertEqual(flow.phase, AttackEndPhase.RESOLVE_NON_TURN_PLAYER)

    def test_turn_player_trigger_during_non_turn_resolution_gets_priority(self):
        flow = AttackEndFlow()
        flow, _ = flow.collect_triggers((), ("n1", "n2"), detection_complete=True)
        flow, _ = flow.start_effect("n1")
        flow, _ = flow.finish_effect("n1", resolution_confirmed=True,
                                     newly_triggered_turn_ids=("t-new",))
        self.assertEqual(flow.phase, AttackEndPhase.RESOLVE_TURN_PLAYER)
        flow, _ = flow.start_effect("t-new")
        flow, _ = flow.finish_effect("t-new", resolution_confirmed=True)
        self.assertEqual(flow.phase, AttackEndPhase.RESOLVE_NON_TURN_PLAYER)
        flow, result = flow.start_effect("n2")
        self.assertEqual(result.status, DecisionStatus.LEGAL)

    def test_turn_trigger_from_final_non_turn_effect_does_not_reenter_drained_queue(self):
        flow = AttackEndFlow()
        flow, _ = flow.collect_triggers((), ("n1",), detection_complete=True)
        flow, _ = flow.start_effect("n1")
        flow, _ = flow.finish_effect(
            "n1", resolution_confirmed=True,
            newly_triggered_turn_ids=("t-new",),
        )
        self.assertEqual(flow.phase, AttackEndPhase.RESOLVE_TURN_PLAYER)
        flow, _ = flow.start_effect("t-new")
        flow, result = flow.finish_effect("t-new", resolution_confirmed=True)
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, AttackEndPhase.EXPIRE_COMBAT_EFFECTS)

    def test_combat_effects_cannot_expire_before_triggers_finish(self):
        flow = AttackEndFlow()
        flow, _ = flow.collect_triggers(("t1",), (), detection_complete=True)
        next_flow, result = flow.expire_combat_effects(all_attack_and_block_effects_expired=True)
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertIs(next_flow, flow)

    def test_no_triggers_moves_to_expiration(self):
        flow, result = AttackEndFlow().collect_triggers((), (), detection_complete=True)
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, AttackEndPhase.EXPIRE_COMBAT_EFFECTS)
        flow, result = flow.expire_combat_effects(all_attack_and_block_effects_expired=True)
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, AttackEndPhase.COMPLETE)

    def test_non_boolean_or_false_detection_acknowledgement_is_unknown_and_immutable(self):
        for value in (False, 1, "yes", None):
            with self.subTest(value=value):
                flow = AttackEndFlow()
                next_flow, result = flow.collect_triggers((), (), detection_complete=value)
                self.assertEqual(result.status, DecisionStatus.UNKNOWN)
                self.assertIs(next_flow, flow)

    def test_non_boolean_or_false_resolution_acknowledgement_is_unknown_and_immutable(self):
        for value in (False, 1, "yes", None):
            with self.subTest(value=value):
                flow, _ = AttackEndFlow().collect_triggers(("t1",), (), detection_complete=True)
                flow, _ = flow.start_effect("t1")
                next_flow, result = flow.finish_effect("t1", resolution_confirmed=value)
                self.assertEqual(result.status, DecisionStatus.UNKNOWN)
                self.assertIs(next_flow, flow)

    def test_non_boolean_or_false_expiry_acknowledgement_is_unknown_and_immutable(self):
        for value in (False, 1, "yes", None):
            with self.subTest(value=value):
                flow, _ = AttackEndFlow().collect_triggers((), (), detection_complete=True)
                next_flow, result = flow.expire_combat_effects(
                    all_attack_and_block_effects_expired=value
                )
                self.assertEqual(result.status, DecisionStatus.UNKNOWN)
                self.assertIs(next_flow, flow)

    def test_finish_effect_rejects_corrupt_non_resolution_phase_immutably(self):
        flow = AttackEndFlow(
            phase=AttackEndPhase.COMPLETE,
            turn_effect_ids=("t1",),
            resolving_id="t1",
        )
        unchanged, result = flow.finish_effect("t1", resolution_confirmed=True)
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertIs(unchanged, flow)

    def test_malformed_trigger_collection_containers_fail_closed(self):
        flow = AttackEndFlow()
        cases = (
            (None, ()), (1, ()), (["t1"], ()), (("t1",), None),
            (("t1",), 1), (("t1",), ["n1"]),
        )
        for turn_ids, non_turn_ids in cases:
            with self.subTest(turn_ids=turn_ids, non_turn_ids=non_turn_ids):
                unchanged, result = flow.collect_triggers(
                    turn_ids, non_turn_ids, detection_complete=True)
                self.assertEqual(result.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)

    def test_malformed_trigger_ids_fail_closed_without_raising(self):
        flow = AttackEndFlow()
        cases = ((None,), (1,), ("" ,), ("t1", 2), ("t1", None))
        for ids in cases:
            with self.subTest(ids=ids):
                unchanged, result = flow.collect_triggers(
                    ids, (), detection_complete=True)
                self.assertEqual(result.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)

    def test_malformed_new_trigger_collections_fail_closed_without_mutation(self):
        initial = AttackEndFlow()
        flow, _ = initial.collect_triggers(("t1",), (), detection_complete=True)
        flow, _ = flow.start_effect("t1")
        cases = (
            (None, ()), (1, ()), (["new"], ()), (("new",), None),
            (("new",), 1), (("new",), ["other"]),
            ((None,), ()), ((2,), ()), (("",), ()),
        )
        for turn_ids, non_turn_ids in cases:
            with self.subTest(turn_ids=turn_ids, non_turn_ids=non_turn_ids):
                unchanged, result = flow.finish_effect(
                    "t1", resolution_confirmed=True,
                    newly_triggered_turn_ids=turn_ids,
                    newly_triggered_non_turn_ids=non_turn_ids)
                self.assertEqual(result.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)


if __name__ == "__main__":
    unittest.main()

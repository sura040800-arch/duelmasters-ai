import unittest

from duelmasters_ai.rules.attack_trigger_flow import AttackTriggerFlow, AttackTriggerPhase
from duelmasters_ai.rules.status import DecisionStatus


class AttackTriggerFlowTests(unittest.TestCase):
    def prepared(self, **kwargs):
        flow = AttackTriggerFlow("turn", "nonturn", **kwargs)
        flow, result = flow.confirm_attack_snapshot(snapshot_verified=True)
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        return flow

    def test_requires_attack_time_snapshot_before_turn_declarations(self):
        flow = AttackTriggerFlow("turn", "nonturn", turn_effects=("t1",))
        next_flow, result = flow.declare_optional("turn", (), declarations_verified=True)
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)

    def test_turn_player_effects_precede_non_turn_declarations(self):
        flow = self.prepared(turn_effects=("t1",), non_turn_effects=("n1",))
        flow, result = flow.declare_optional("turn", ("t1",), declarations_verified=True)
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        flow, _ = flow.start_effect("t1")
        flow, _ = flow.finish_effect("t1", resolution_confirmed=True)
        flow, result = flow.advance(current_group_complete=True)
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, AttackTriggerPhase.NON_TURN_PLAYER_DECLARATIONS)

    def test_non_turn_trigger_can_be_supplied_after_turn_effects(self):
        flow = self.prepared()
        flow, _ = flow.declare_optional("turn", (), declarations_verified=True)
        flow, _ = flow.advance(current_group_complete=True)
        flow, result = flow.declare_optional("nonturn", ("n1",), declarations_verified=True)
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, AttackTriggerPhase.NON_TURN_PLAYER_EFFECTS)
        flow, _ = flow.start_effect("n1")
        flow, _ = flow.finish_effect("n1", resolution_confirmed=True)
        flow, result = flow.advance(current_group_complete=True)
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, AttackTriggerPhase.COMPLETE)

    def test_turn_effect_interrupts_non_turn_effect_after_current_resolution(self):
        flow = self.prepared(non_turn_effects=("n1", "n2"))
        flow, _ = flow.declare_optional("turn", (), declarations_verified=True)
        flow, _ = flow.advance(current_group_complete=True)
        flow, _ = flow.declare_optional("nonturn", ("n1", "n2"), declarations_verified=True)
        flow, _ = flow.start_effect("n1")
        flow, _ = flow.finish_effect("n1", resolution_confirmed=True,
                                     new_turn_effect_ids=("t-new",))
        flow, result = flow.start_effect("t-new")
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        flow, _ = flow.finish_effect("t-new", resolution_confirmed=True)
        flow, result = flow.start_effect("n2")
        self.assertEqual(result.status, DecisionStatus.LEGAL)

    def test_finish_effect_rejects_non_tuple_interrupt_ids_without_raising(self):
        flow = self.prepared()
        flow, _ = flow.declare_optional("turn", (), declarations_verified=True)
        flow, _ = flow.advance(current_group_complete=True)
        flow, _ = flow.declare_optional("nonturn", ("n1",), declarations_verified=True)
        flow, _ = flow.start_effect("n1")
        for malformed in (None, "t-new", [ "t-new" ], (None,), (" ",), ("x", "x")):
            next_flow, result = flow.finish_effect(
                "n1", resolution_confirmed=True, new_turn_effect_ids=malformed
            )
            self.assertEqual(result.status, DecisionStatus.UNKNOWN)
            self.assertEqual(next_flow, flow)

    def test_start_effect_rejects_invalid_id_without_raising(self):
        flow = self.prepared()
        flow, _ = flow.declare_optional("turn", ("t1",), declarations_verified=True)
        for malformed in (None, "", "   ", 7):
            next_flow, result = flow.start_effect(malformed)
            self.assertEqual(result.status, DecisionStatus.UNKNOWN)
            self.assertEqual(next_flow, flow)

    def test_wrong_player_cannot_declare(self):
        flow = self.prepared()
        next_flow, result = flow.declare_optional("nonturn", (), declarations_verified=True)
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)


if __name__ == "__main__":
    unittest.main()

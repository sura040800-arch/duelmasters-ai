import unittest

from duelmasters_ai.rules.block_trigger_flow import BlockTriggerFlow, BlockTriggerPhase, SOURCE
from duelmasters_ai.rules.status import DecisionStatus


class BlockTriggerFlowTests(unittest.TestCase):
    def test_source_references_current_official_rule_version(self):
        self.assertIn("Ver.1.55 507.3d-g", SOURCE)

    def test_turn_player_declares_and_resolves_before_non_turn_declaration(self):
        flow = BlockTriggerFlow("turn", "nonturn", turn_effects=("optional-t",))
        flow, decision = flow.declare_optional("turn", ("optional-t",), declarations_verified=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        flow, decision = flow.start_effect("optional-t")
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        flow, decision = flow.finish_effect("optional-t", resolution_confirmed=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        flow, decision = flow.advance(current_group_complete=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, BlockTriggerPhase.NON_TURN_PLAYER_DECLARATIONS)

    def test_non_turn_effects_wait_until_declaration_then_resolve(self):
        flow = BlockTriggerFlow("turn", "nonturn", non_turn_effects=("n1", "n2"))
        flow, _ = flow.declare_optional("turn", (), declarations_verified=True)
        flow, _ = flow.advance(current_group_complete=True)
        flow, _ = flow.declare_optional("nonturn", (), declarations_verified=True)
        self.assertEqual(flow.phase, BlockTriggerPhase.NON_TURN_PLAYER_EFFECTS)
        flow, decision = flow.start_effect("n1")
        self.assertEqual(decision.status, DecisionStatus.LEGAL)

    def test_turn_player_trigger_during_non_turn_resolution_interrupts_after_current_effect(self):
        flow = BlockTriggerFlow("turn", "nonturn", non_turn_effects=("n1", "n2"))
        flow, _ = flow.declare_optional("turn", (), declarations_verified=True)
        flow, _ = flow.advance(current_group_complete=True)
        flow, _ = flow.declare_optional("nonturn", (), declarations_verified=True)
        flow, _ = flow.start_effect("n1")
        flow, _ = flow.finish_effect("n1", resolution_confirmed=True,
                                     new_turn_effect_ids=("t-new",))
        self.assertEqual(flow.turn_interrupts, ("t-new",))
        flow, decision = flow.start_effect("t-new")
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        flow, _ = flow.finish_effect("t-new", resolution_confirmed=True)
        flow, decision = flow.start_effect("n2")
        self.assertEqual(decision.status, DecisionStatus.LEGAL)

    def test_declaration_rejects_malformed_effect_id_collections(self):
        flow = BlockTriggerFlow("turn", "nonturn")
        for invalid in (None, ["effect"], ("",), (1,), ([],)):
            next_flow, decision = flow.declare_optional(
                "turn", invalid, declarations_verified=True
            )
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertEqual(next_flow, flow)

    def test_resolution_rejects_malformed_interrupt_ids(self):
        flow = BlockTriggerFlow("turn", "nonturn", non_turn_effects=("n1",))
        flow, _ = flow.declare_optional("turn", (), declarations_verified=True)
        flow, _ = flow.advance(current_group_complete=True)
        flow, _ = flow.declare_optional("nonturn", (), declarations_verified=True)
        flow, _ = flow.start_effect("n1")
        for invalid in (None, ["t1"], ("",), (1,), ([],)):
            next_flow, decision = flow.finish_effect(
                "n1", resolution_confirmed=True, new_turn_effect_ids=invalid
            )
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertEqual(next_flow, flow)

    def test_constructor_rejects_non_string_player_ids(self):
        with self.assertRaises(ValueError):
            BlockTriggerFlow(1, "nonturn")

    def test_wrong_player_cannot_make_declaration(self):
        flow = BlockTriggerFlow("turn", "nonturn")
        next_flow, decision = flow.declare_optional("nonturn", (), declarations_verified=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)


if __name__ == "__main__":
    unittest.main()

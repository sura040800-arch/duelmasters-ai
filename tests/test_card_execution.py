import unittest
from dataclasses import replace

from duelmasters_ai.rules.card_execution import (
    CardExecution, ExecutionStage, declare_card_execution,
    mark_civilizations_paid, determine_execution_cost,
    mark_execution_mana_paid, mark_pre_execution_done, mark_card_executed,
)
from duelmasters_ai.rules.status import DecisionStatus


class CardExecutionTests(unittest.TestCase):
    def execution(self, stage):
        return CardExecution(
            player_id="p1", card_instance_id="physical-card-1",
            source_zone_id="hand-p1", stage=stage,
            selected_cost_effect_ids=("cost-effect-1",),
            effective_cost=3 if stage in {
                ExecutionStage.COST_DETERMINED, ExecutionStage.MANA_PAID,
                ExecutionStage.PRE_EXECUTION_DONE,
            } else None,
        )

    def test_caller_claims_cannot_authorize_declaration(self):
        result = declare_card_execution(
            player_id="p1", card_instance_id="physical-card-1",
            source_zone_id="hand-p1", prohibited=False,
            alternative_cost_payable=True, cost_effects_checked=True,
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.execution)

    def test_caller_prohibition_claim_is_unknown_not_authoritative_illegal(self):
        result = declare_card_execution(
            player_id="p1", card_instance_id="card-1", source_zone_id="hand-p1",
            prohibited=True, alternative_cost_payable=True,
            cost_effects_checked=True,
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.execution)

    def test_caller_alternative_cost_claim_is_unknown(self):
        result = declare_card_execution(
            player_id="p1", card_instance_id="card-1", source_zone_id="hand-p1",
            prohibited=False, alternative_cost_payable=False,
            cost_effects_checked=True,
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)

    def test_unchecked_cost_effects_fail_closed(self):
        result = declare_card_execution(
            player_id="p1", card_instance_id="card-1", source_zone_id="hand-p1",
            prohibited=False, alternative_cost_payable=True,
            cost_effects_checked=False,
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)

    def test_wrong_order_is_illegal_without_changing_execution(self):
        execution = self.execution(ExecutionStage.HELD)
        result = determine_execution_cost(execution, effective_cost=2, modifiers_checked=True)
        self.assertIs(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertIs(result.execution, execution)

    def test_true_payment_boolean_cannot_advance_civilization_stage(self):
        execution = self.execution(ExecutionStage.HELD)
        result = mark_civilizations_paid(execution, payment_verified=True)
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.execution, execution)

    def test_caller_cost_and_modifier_boolean_cannot_set_cost(self):
        execution = self.execution(ExecutionStage.CIVILIZATIONS_PAID)
        result = determine_execution_cost(execution, effective_cost=3, modifiers_checked=True)
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.execution, execution)

    def test_caller_payment_boolean_and_ids_cannot_advance_mana_stage(self):
        execution = self.execution(ExecutionStage.COST_DETERMINED)
        result = mark_execution_mana_paid(
            execution, payment_verified=True,
            paid_card_ids=("mana-1", "mana-2", "mana-3"),
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.execution, execution)

    def test_caller_omission_of_mana_zone_card_is_unknown(self):
        execution = replace(self.execution(ExecutionStage.COST_DETERMINED), from_mana_zone=True)
        result = mark_execution_mana_paid(
            execution, payment_verified=True, paid_card_ids=("different-card",),
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.execution, execution)

    def test_caller_pre_execution_booleans_cannot_advance_stage(self):
        execution = self.execution(ExecutionStage.MANA_PAID)
        result = mark_pre_execution_done(
            execution, required_actions_checked=True, required_actions_done=True,
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.execution, execution)

    def test_caller_says_required_action_incomplete_is_unknown(self):
        execution = self.execution(ExecutionStage.MANA_PAID)
        result = mark_pre_execution_done(
            execution, required_actions_checked=True, required_actions_done=False,
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.execution, execution)

    def test_caller_cannot_claim_card_execution_completed(self):
        execution = self.execution(ExecutionStage.PRE_EXECUTION_DONE)
        result = mark_card_executed(execution)
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.execution, execution)

    def test_malformed_boolean_and_cost_values_fail_closed(self):
        held = self.execution(ExecutionStage.HELD)
        bad_payment = mark_civilizations_paid(held, payment_verified=1)
        self.assertIs(bad_payment.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(bad_payment.execution, held)
        cost_stage = self.execution(ExecutionStage.CIVILIZATIONS_PAID)
        bad_cost = determine_execution_cost(cost_stage, effective_cost=True, modifiers_checked=True)
        self.assertIs(bad_cost.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(bad_cost.execution, cost_stage)


if __name__ == "__main__":
    unittest.main()

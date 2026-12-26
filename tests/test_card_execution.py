import unittest

from duelmasters_ai.rules.card_execution import (
    ExecutionStage, declare_card_execution, mark_civilizations_paid,
    determine_execution_cost, mark_execution_mana_paid,
    mark_pre_execution_done, mark_card_executed,
)
from duelmasters_ai.rules.status import DecisionStatus


class CardExecutionTests(unittest.TestCase):
    def declared(self, **kwargs):
        return declare_card_execution(
            player_id="p1", card_instance_id="card1", source_zone_id="hand-p1",
            prohibited=False, alternative_cost_payable=True,
            cost_effects_checked=True, **kwargs
        ).execution

    def test_full_ordered_lifecycle(self):
        e = self.declared()
        self.assertEqual(e.stage, ExecutionStage.HELD)
        e = mark_civilizations_paid(e, payment_verified=True).execution
        e = determine_execution_cost(e, effective_cost=3, modifiers_checked=True).execution
        e = mark_execution_mana_paid(e, payment_verified=True).execution
        e = mark_pre_execution_done(e, required_actions_checked=True,
                                    required_actions_done=True).execution
        result = mark_card_executed(e)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.execution.stage, ExecutionStage.EXECUTED)

    def test_prohibited_card_cannot_be_declared(self):
        result = declare_card_execution(
            player_id="p1", card_instance_id="c", source_zone_id="hand",
            prohibited=True, alternative_cost_payable=True,
            cost_effects_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertIsNone(result.execution)

    def test_unchecked_cost_effects_fail_closed(self):
        result = declare_card_execution(
            player_id="p1", card_instance_id="c", source_zone_id="hand",
            prohibited=False, alternative_cost_payable=True,
            cost_effects_checked=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_wrong_order_is_rejected(self):
        e = self.declared()
        result = determine_execution_cost(e, effective_cost=2, modifiers_checked=True)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.execution.stage, ExecutionStage.HELD)


    def test_mana_zone_card_must_pay_its_own_cost(self):
        e = declare_card_execution(
            player_id="p1", card_instance_id="mana-card", source_zone_id="mana-p1",
            prohibited=False, alternative_cost_payable=True,
            cost_effects_checked=True, from_mana_zone=True,
        ).execution
        e = mark_civilizations_paid(e, payment_verified=True).execution
        e = determine_execution_cost(e, effective_cost=2, modifiers_checked=True).execution
        missing = mark_execution_mana_paid(e, payment_verified=True,
                                           paid_card_ids=("other",))
        self.assertEqual(missing.decision.status, DecisionStatus.ILLEGAL)
        valid = mark_execution_mana_paid(e, payment_verified=True,
                                         paid_card_ids=("mana-card", "other"))
        self.assertEqual(valid.decision.status, DecisionStatus.LEGAL)

    def test_malformed_execution_record_returns_unknown_without_crashing(self):
        result = mark_civilizations_paid(None, payment_verified=True)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.execution)

    def test_non_boolean_verification_flag_returns_unknown(self):
        result = declare_card_execution(
            player_id="p1", card_instance_id="c", source_zone_id="hand",
            prohibited=False, alternative_cost_payable=True,
            cost_effects_checked=1,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.execution)

    def test_non_integer_or_boolean_cost_returns_unknown(self):
        e = self.declared()
        e = mark_civilizations_paid(e, payment_verified=True).execution
        for cost in (True, "2"):
            result = determine_execution_cost(
                e, effective_cost=cost, modifiers_checked=True
            )
            self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_unchecked_pre_execution_actions_fail_closed(self):
        e = self.declared()
        e = mark_civilizations_paid(e, payment_verified=True).execution
        e = determine_execution_cost(e, effective_cost=2, modifiers_checked=True).execution
        e = mark_execution_mana_paid(e, payment_verified=True).execution
        result = mark_pre_execution_done(e, required_actions_checked=False,
                                         required_actions_done=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)


if __name__ == "__main__":
    unittest.main()

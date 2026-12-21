import unittest

from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.turn_steps import (
    DrawStepFacts,
    ManaChargeFacts,
    evaluate_draw_step,
    evaluate_mana_charge,
)


class DrawStepTests(unittest.TestCase):
    def test_first_player_first_turn_skips_draw(self):
        result = evaluate_draw_step(DrawStepFacts(True, True, True, True))
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertIn("飛ばす", result.reason)

    def test_other_turn_draw_is_candidate(self):
        result = evaluate_draw_step(DrawStepFacts(False, True, True, True))
        self.assertEqual(result.status, DecisionStatus.LEGAL)

    def test_unchecked_replacement_effects_fail_closed(self):
        result = evaluate_draw_step(DrawStepFacts(False, False, False, True))
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)

    def test_empty_deck_is_not_guessed(self):
        result = evaluate_draw_step(DrawStepFacts(False, False, True, False))
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)

    def test_malformed_draw_facts_fail_closed(self):
        for facts in (None, DrawStepFacts(1, False, True, True)):
            with self.subTest(facts=facts):
                self.assertEqual(evaluate_draw_step(facts).status, DecisionStatus.UNKNOWN)


class ManaChargeTests(unittest.TestCase):
    def test_mana_charge_is_optional(self):
        result = evaluate_mana_charge(
            ManaChargeFacts(True, 1, 0, False), choose_to_charge=False
        )
        self.assertEqual(result.status, DecisionStatus.LEGAL)

    def test_normal_single_charge_candidate(self):
        result = evaluate_mana_charge(
            ManaChargeFacts(True, 1, 0, True), choose_to_charge=True
        )
        self.assertEqual(result.status, DecisionStatus.LEGAL)

    def test_cannot_exceed_charge_limit(self):
        result = evaluate_mana_charge(
            ManaChargeFacts(True, 1, 1, True), choose_to_charge=True
        )
        self.assertEqual(result.status, DecisionStatus.ILLEGAL)

    def test_effects_must_be_checked(self):
        result = evaluate_mana_charge(
            ManaChargeFacts(False, 1, 0, True), choose_to_charge=True
        )
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)

    def test_cannot_charge_without_hand_card(self):
        result = evaluate_mana_charge(
            ManaChargeFacts(True, 1, 0, False), choose_to_charge=True
        )
        self.assertEqual(result.status, DecisionStatus.ILLEGAL)

    def test_malformed_mana_charge_facts_fail_closed(self):
        malformed = (
            ManaChargeFacts(True, True, 0, True),
            ManaChargeFacts(True, 1, False, True),
            ManaChargeFacts(True, 1, 0, 1),
        )
        for facts in malformed:
            with self.subTest(facts=facts):
                self.assertEqual(
                    evaluate_mana_charge(facts, choose_to_charge=True).status,
                    DecisionStatus.UNKNOWN,
                )
        self.assertEqual(
            evaluate_mana_charge(
                ManaChargeFacts(True, 1, 0, True), choose_to_charge=1
            ).status,
            DecisionStatus.UNKNOWN,
        )


if __name__ == "__main__":
    unittest.main()

import unittest

from duelmasters_ai.ai import ActionCandidate, select_legal_action
from duelmasters_ai.rules.status import DecisionStatus, RuleDecision


class DecisionPolicyTests(unittest.TestCase):
    def legal(self):
        return RuleDecision(DecisionStatus.LEGAL, "verified", "test-rule")

    def unknown(self):
        return RuleDecision(DecisionStatus.UNKNOWN, "not verified", "test-rule")

    def illegal(self):
        return RuleDecision(DecisionStatus.ILLEGAL, "not legal", "test-rule")

    def test_selects_highest_scored_legal_candidate_only(self):
        result = select_legal_action((
            ActionCandidate("unknown-high", self.unknown(), 1000),
            ActionCandidate("legal-low", self.legal(), 1),
            ActionCandidate("illegal-mid", self.illegal(), 500),
            ActionCandidate("legal-high", self.legal(), 5),
        ))
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.candidate_id, "legal-high")
        self.assertEqual(result.strategy_score, 5.0)

    def test_unknown_candidate_cannot_be_upgraded_by_score(self):
        result = select_legal_action((ActionCandidate("unknown", self.unknown(), 999),))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_unknown_takes_precedence_when_no_candidate_is_legal(self):
        result = select_legal_action((
            ActionCandidate("illegal", self.illegal()),
            ActionCandidate("unknown", self.unknown()),
        ))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_all_illegal_candidates_return_illegal(self):
        result = select_legal_action((
            ActionCandidate("one", self.illegal()),
            ActionCandidate("two", self.illegal()),
        ))
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertIsNone(result.candidate_id)

    def test_ties_preserve_rule_layer_candidate_order(self):
        result = select_legal_action((
            ActionCandidate("first", self.legal(), 3),
            ActionCandidate("second", self.legal(), 3),
        ))
        self.assertEqual(result.candidate_id, "first")

    def test_duplicate_candidate_ids_fail_closed(self):
        result = select_legal_action((
            ActionCandidate("same", self.legal(), 1),
            ActionCandidate("same", self.legal(), 2),
        ))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_non_finite_strategy_score_fails_closed(self):
        result = select_legal_action((ActionCandidate("bad", self.legal(), float("nan")),))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_empty_candidate_set_fails_closed(self):
        result = select_legal_action(())
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_malformed_candidate_object_fails_closed(self):
        result = select_legal_action((object(),))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_non_collection_candidate_input_fails_closed(self):
        result = select_legal_action(None)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_overflowing_integer_score_fails_closed(self):
        result = select_legal_action((
            ActionCandidate("overflow", self.legal(), 10 ** 10000),
        ))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)


if __name__ == "__main__":
    unittest.main()

import unittest

from duelmasters_ai.rules import DecisionStatus, RuleDecision, unsupported


class RuleDecisionTests(unittest.TestCase):
    def test_only_verified_legal_action_may_execute(self):
        self.assertTrue(RuleDecision(DecisionStatus.LEGAL, "verified").may_execute)
        self.assertFalse(RuleDecision(DecisionStatus.ILLEGAL, "illegal").may_execute)
        self.assertFalse(RuleDecision(DecisionStatus.UNKNOWN, "unknown").may_execute)

    def test_unsupported_feature_fails_closed(self):
        decision = unsupported("未実装の置換効果", "公式条項確認待ち")
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertFalse(decision.may_execute)
        self.assertIn("未対応", decision.reason)


if __name__ == "__main__":
    unittest.main()

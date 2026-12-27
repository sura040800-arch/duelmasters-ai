import unittest

from duelmasters_ai.ai import (
    ActionCandidate,
    LinearStrategyEvaluator,
    StrategyFeatureSnapshot,
    select_with_strategy,
)
from duelmasters_ai.rules.status import DecisionStatus, RuleDecision


class StrategyEvaluationTests(unittest.TestCase):
    def setUp(self):
        self.evaluator = LinearStrategyEvaluator(
            weights=(("board", 2.0), ("resource", -1.0)),
            policy_version="baseline-v1",
        )

    def candidate(self, candidate_id, status=DecisionStatus.LEGAL, revision=4):
        return ActionCandidate(
            candidate_id,
            RuleDecision(status, "fixture", "verified-test-rule"),
            0.0,
            revision,
        )

    def snapshot(self, board, resource, revision=4):
        return StrategyFeatureSnapshot(
            revision, (("board", board), ("resource", resource))
        )

    def select(self, candidates, snapshots, revision=4):
        return select_with_strategy(
            candidates, snapshots, self.evaluator,
            current_state_revision=revision,
        )

    def test_selects_highest_weighted_score_among_legal_candidates(self):
        result = self.select(
            [self.candidate("a"), self.candidate("b")],
            (("a", self.snapshot(2, 0)), ("b", self.snapshot(4, 1))),
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.candidate_id, "b")
        self.assertEqual(result.strategy_score, 7.0)

    def test_unknown_high_feature_value_is_never_selected(self):
        result = self.select(
            [self.candidate("unknown", DecisionStatus.UNKNOWN),
             self.candidate("legal")],
            (("legal", self.snapshot(1, 0)),),
        )
        self.assertEqual(result.candidate_id, "legal")

    def test_illegal_candidate_is_never_selected(self):
        result = self.select(
            [self.candidate("illegal", DecisionStatus.ILLEGAL),
             self.candidate("legal")],
            (("legal", self.snapshot(1, 0)),),
        )
        self.assertEqual(result.candidate_id, "legal")

    def test_missing_legal_candidate_features_return_unknown(self):
        result = self.select([self.candidate("a")], ())
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_stale_feature_snapshot_returns_unknown(self):
        result = self.select(
            [self.candidate("a")],
            (("a", self.snapshot(1, 0, revision=3)),),
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_missing_feature_returns_unknown(self):
        result = self.select(
            [self.candidate("a")],
            (("a", StrategyFeatureSnapshot(4, (("board", 1),))),),
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_extra_feature_returns_unknown(self):
        result = self.select(
            [self.candidate("a")],
            (("a", StrategyFeatureSnapshot(
                4, (("board", 1), ("resource", 0), ("hidden_hand", 99))
            )),),
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_non_finite_feature_returns_unknown(self):
        result = self.select(
            [self.candidate("a")],
            (("a", self.snapshot(float("nan"), 0)),),
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_boolean_feature_is_not_numeric_evidence(self):
        result = self.select(
            [self.candidate("a")],
            (("a", self.snapshot(True, 0)),),
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_duplicate_feature_names_return_unknown(self):
        result = self.select(
            [self.candidate("a")],
            (("a", StrategyFeatureSnapshot(
                4, (("board", 1), ("board", 2), ("resource", 0))
            )),),
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_duplicate_snapshot_candidate_id_returns_unknown(self):
        snap = self.snapshot(1, 0)
        result = self.select(
            [self.candidate("a")], (("a", snap), ("a", snap))
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_unknown_candidate_needs_no_strategy_snapshot(self):
        result = self.select(
            [self.candidate("unknown", DecisionStatus.UNKNOWN)], ()
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_policy_requires_version_and_valid_weights(self):
        invalid = LinearStrategyEvaluator(weights=(("board", float("inf")),),
                                          policy_version="baseline-v1")
        result = select_with_strategy(
            [self.candidate("a")],
            (("a", self.snapshot(1, 0)),),
            invalid,
            current_state_revision=4,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_candidate_revision_mismatch_returns_unknown(self):
        result = self.select(
            [self.candidate("a", revision=3)],
            (("a", self.snapshot(1, 0)),),
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)


if __name__ == "__main__":
    unittest.main()

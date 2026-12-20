import unittest

from duelmasters_ai.ai import (ActionCandidate, select_legal_action, select_legal_action_for_state)
from duelmasters_ai.game import GameState, PlayerState, ZoneState
from duelmasters_ai.rules.status import DecisionStatus, RuleDecision


class DecisionPolicyTests(unittest.TestCase):
    def candidate(self, candidate_id, decision, score=0, revision=7):
        return ActionCandidate(candidate_id, decision, score, revision)

    def select(self, candidates, revision=7):
        return select_legal_action(candidates, current_state_revision=revision)

    def legal(self):
        return RuleDecision(DecisionStatus.LEGAL, "verified", "test-rule")

    def unknown(self):
        return RuleDecision(DecisionStatus.UNKNOWN, "not verified", "test-rule")

    def illegal(self):
        return RuleDecision(DecisionStatus.ILLEGAL, "not legal", "test-rule")

    def test_selects_highest_scored_legal_candidate_only(self):
        result = self.select((
            self.candidate("unknown-high", self.unknown(), 1000),
            self.candidate("legal-low", self.legal(), 1),
            self.candidate("illegal-mid", self.illegal(), 500),
            self.candidate("legal-high", self.legal(), 5),
        ))
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.candidate_id, "legal-high")
        self.assertEqual(result.strategy_score, 5.0)

    def test_unknown_candidate_cannot_be_upgraded_by_score(self):
        result = self.select((self.candidate("unknown", self.unknown(), 999),))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_unknown_takes_precedence_when_no_candidate_is_legal(self):
        result = self.select((
            self.candidate("illegal", self.illegal()),
            self.candidate("unknown", self.unknown()),
        ))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_all_illegal_candidates_return_illegal(self):
        result = self.select((
            self.candidate("one", self.illegal()),
            self.candidate("two", self.illegal()),
        ))
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertIsNone(result.candidate_id)

    def test_ties_preserve_rule_layer_candidate_order(self):
        result = self.select((
            self.candidate("first", self.legal(), 3),
            self.candidate("second", self.legal(), 3),
        ))
        self.assertEqual(result.candidate_id, "first")

    def test_duplicate_candidate_ids_fail_closed(self):
        result = self.select((
            self.candidate("same", self.legal(), 1),
            self.candidate("same", self.legal(), 2),
        ))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_non_finite_strategy_score_fails_closed(self):
        result = self.select((self.candidate("bad", self.legal(), float("nan")),))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_empty_candidate_set_fails_closed(self):
        result = self.select(())
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_malformed_candidate_object_fails_closed(self):
        result = self.select((object(),))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_non_collection_candidate_input_fails_closed(self):
        result = self.select(None)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_overflowing_integer_score_fails_closed(self):
        result = self.select((self.candidate("overflow", self.legal(), 10 ** 10000),))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_stale_candidate_revision_fails_closed(self):
        result = self.select((self.candidate("stale", self.legal(), revision=6),))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_missing_candidate_revision_fails_closed(self):
        result = self.select((ActionCandidate("missing-revision", self.legal()),))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_invalid_current_revision_fails_closed(self):
        result = self.select((self.candidate("valid", self.legal()),), revision=True)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_state_bound_selection_uses_actual_game_revision(self):
        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (ZoneState("hand-p1", owner_id="p1"),),
            "p1",
            revision=7,
        )
        result = select_legal_action_for_state(
            state, (self.candidate("legal", self.legal(), revision=7),)
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.candidate_id, "legal")

    def test_state_bound_selection_rejects_stale_candidate(self):
        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (),
            "p1",
            revision=8,
        )
        result = select_legal_action_for_state(
            state, (self.candidate("stale", self.legal(), revision=7),)
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_state_bound_selection_rejects_invalid_game_state(self):
        state = GameState((PlayerState("p1"),), (), "p2", revision=7)
        result = select_legal_action_for_state(
            state, (self.candidate("candidate", self.legal(), revision=7),)
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)

    def test_state_bound_selection_rejects_non_game_state(self):
        result = select_legal_action_for_state(
            object(), (self.candidate("candidate", self.legal(), revision=7),)
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.candidate_id)


if __name__ == "__main__":
    unittest.main()

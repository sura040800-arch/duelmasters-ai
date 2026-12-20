import unittest
from dataclasses import replace

from duelmasters_ai.game import GameState, PlayerState, ZoneState
from duelmasters_ai.rules.sba_cycle import (
    SBAEvaluation, SBABatchApplication, run_sba_check_cycle,
)
from duelmasters_ai.rules.status import DecisionStatus, RuleDecision


class SBACycleTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (ZoneState("battle", (), None),),
            "p1",
        )

    def test_rechecks_after_atomic_batches_until_stable(self):
        seen = []
        def evaluate(state):
            seen.append(state.revision)
            if state.revision == 0:
                return SBAEvaluation(RuleDecision(DecisionStatus.LEGAL, "ok"), ("a", "b"), True, True)
            if state.revision == 1:
                return SBAEvaluation(RuleDecision(DecisionStatus.LEGAL, "ok"), ("c",), True, True)
            return SBAEvaluation(RuleDecision(DecisionStatus.LEGAL, "ok"), (), True, True)

        def apply(state, ids):
            self.assertEqual(ids, ("a", "b") if state.revision == 0 else ("c",))
            return SBABatchApplication(
                RuleDecision(DecisionStatus.LEGAL, "batch"),
                replace(state, revision=state.revision + 1),
                f"event-{state.revision}",
            )

        result = run_sba_check_cycle(self.state, evaluate=evaluate, apply_batch=apply)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertTrue(result.stable)
        self.assertEqual(result.passes, 3)
        self.assertEqual(result.batches_applied, 2)
        self.assertEqual(seen, [0, 1, 2])

    def test_incomplete_detection_fails_closed(self):
        result = run_sba_check_cycle(
            self.state,
            evaluate=lambda s: SBAEvaluation(
                RuleDecision(DecisionStatus.LEGAL, "partial"), (), False, True),
            apply_batch=lambda s, ids: self.fail("must not apply"),
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertFalse(result.stable)
        self.assertEqual(result.game_state, self.state)

    def test_continuous_effects_must_be_accounted_for(self):
        result = run_sba_check_cycle(
            self.state,
            evaluate=lambda s: SBAEvaluation(
                RuleDecision(DecisionStatus.LEGAL, "unchecked"), (), True, False),
            apply_batch=lambda s, ids: self.fail("must not apply"),
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_all_actions_in_pass_are_sent_as_one_batch(self):
        batches = []
        def apply(state, ids):
            batches.append(ids)
            return SBABatchApplication(
                RuleDecision(DecisionStatus.LEGAL, "ok"),
                replace(state, revision=state.revision + 1), "event-1")
        result = run_sba_check_cycle(
            self.state,
            evaluate=lambda s: SBAEvaluation(
                RuleDecision(DecisionStatus.LEGAL, "ok"),
                ("power-zero-1", "orphan-weapon-1"), True, True)
                if s.revision == 0 else SBAEvaluation(
                    RuleDecision(DecisionStatus.LEGAL, "stable"), (), True, True),
            apply_batch=apply,
        )
        self.assertEqual(batches, [("power-zero-1", "orphan-weapon-1")])
        self.assertTrue(result.stable)

    def test_non_progressing_batch_fails_closed(self):
        result = run_sba_check_cycle(
            self.state,
            evaluate=lambda s: SBAEvaluation(
                RuleDecision(DecisionStatus.LEGAL, "action"), ("a",), True, True),
            apply_batch=lambda s, ids: SBABatchApplication(
                RuleDecision(DecisionStatus.LEGAL, "fake"), s, "event"),
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_zero_pass_limit_fails_closed(self):
        result = run_sba_check_cycle(
            self.state, evaluate=lambda s: self.fail("must not evaluate"),
            apply_batch=lambda s, ids: self.fail("must not apply"), max_passes=0)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)


if __name__ == "__main__":
    unittest.main()

import unittest

from duelmasters_ai.rules import (
    ActionProposal,
    DecisionStatus,
    RuleDecision,
    RuleRegistry,
)


class RuleRegistryTests(unittest.TestCase):
    def test_unregistered_action_is_unknown_and_cannot_execute(self):
        registry = RuleRegistry()
        result = registry.evaluate(object(), ActionProposal("attack", "p1"))
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertFalse(result.may_execute)

    def test_registration_requires_official_reference(self):
        registry = RuleRegistry()
        with self.assertRaises(ValueError):
            registry.register(
                "attack",
                lambda state, action: RuleDecision(DecisionStatus.LEGAL, "test"),
                "",
            )

    def test_verified_checker_can_return_legal_with_reference(self):
        registry = RuleRegistry()
        registry.register(
            "test_action",
            lambda state, action: RuleDecision(DecisionStatus.LEGAL, "検証済み"),
            "総合ゲームルール Ver.X 条項確認済み",
        )
        result = registry.evaluate(object(), ActionProposal("test_action", "p1"))
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertTrue(result.may_execute)
        self.assertEqual(result.rule_reference, "総合ゲームルール Ver.X 条項確認済み")

    def test_checker_cannot_return_non_decision_and_gain_legality(self):
        registry = RuleRegistry()
        registry.register("broken", lambda state, action: True, "公式条項確認済み")
        result = registry.evaluate(object(), ActionProposal("broken", "p1"))
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertFalse(result.may_execute)

    def test_checker_exception_fails_closed(self):
        registry = RuleRegistry()

        def broken(state, action):
            raise RuntimeError("unexpected failure")

        registry.register("broken", broken, "公式条項確認済み")
        result = registry.evaluate(object(), ActionProposal("broken", "p1"))
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertFalse(result.may_execute)
        self.assertEqual(result.rule_reference, "公式条項確認済み")

    def test_malformed_proposal_fails_closed(self):
        registry = RuleRegistry()
        result = registry.evaluate(object(), object())
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertFalse(result.may_execute)

    def test_malformed_checker_decision_fails_closed(self):
        registry = RuleRegistry()
        registry.register(
            "bad_status",
            lambda state, action: RuleDecision("legal", "not an enum"),
            "公式条項確認済み",
        )
        result = registry.evaluate(object(), ActionProposal("bad_status", "p1"))
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertFalse(result.may_execute)

    def test_non_callable_checker_is_rejected(self):
        registry = RuleRegistry()
        with self.assertRaises(ValueError):
            registry.register("attack", None, "公式条項確認済み")

    def test_state_bound_evaluation_rejects_unknown_actor(self):
        from duelmasters_ai.game import CardCatalog, GameState, PlayerState
        from duelmasters_ai.rules import evaluate_proposal_for_state

        result = evaluate_proposal_for_state(
            GameState((PlayerState("p1"),), (), "p1"),
            CardCatalog(()),
            RuleRegistry(),
            ActionProposal("attack", "p2"),
        )
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertFalse(result.may_execute)

    def test_state_bound_evaluation_rejects_missing_card_definition(self):
        from duelmasters_ai.game import CardCatalog, CardInstance, GameState, PlayerState, ZoneState
        from duelmasters_ai.rules import evaluate_proposal_for_state

        state = GameState(
            (PlayerState("p1"),),
            (ZoneState("hand", (CardInstance("c1", "missing", "p1"),), "p1"),),
            "p1",
        )
        result = evaluate_proposal_for_state(
            state, CardCatalog(()), RuleRegistry(), ActionProposal("attack", "p1")
        )
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertFalse(result.may_execute)

    def test_state_bound_evaluation_delegates_only_after_validation(self):
        from duelmasters_ai.game import CardCatalog, GameState, PlayerState
        from duelmasters_ai.rules import evaluate_proposal_for_state

        registry = RuleRegistry()
        registry.register(
            "test_action",
            lambda state, action: RuleDecision(DecisionStatus.LEGAL, "checked"),
            "official test reference",
        )
        result = evaluate_proposal_for_state(
            GameState((PlayerState("p1"),), (), "p1"),
            CardCatalog(()),
            registry,
            ActionProposal("test_action", "p1"),
        )
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(result.rule_reference, "official test reference")

    def test_batch_evaluation_preserves_proposal_order_and_unknowns(self):
        from duelmasters_ai.game import CardCatalog, GameState, PlayerState
        from duelmasters_ai.rules import evaluate_proposals_for_state

        registry = RuleRegistry()
        registry.register(
            "known",
            lambda state, action: RuleDecision(DecisionStatus.LEGAL, "checked"),
            "official test reference",
        )
        proposals = (
            ActionProposal("known", "p1"),
            ActionProposal("not_registered", "p1"),
        )
        results = evaluate_proposals_for_state(
            GameState((PlayerState("p1"),), (), "p1"),
            CardCatalog(()),
            registry,
            proposals,
        )
        self.assertEqual(
            tuple(result.status for result in results),
            (DecisionStatus.LEGAL, DecisionStatus.UNKNOWN),
        )
        self.assertEqual(results[0].rule_reference, "official test reference")
        self.assertFalse(results[1].may_execute)

    def test_batch_evaluation_rejects_malformed_batch(self):
        from duelmasters_ai.game import CardCatalog, GameState, PlayerState
        from duelmasters_ai.rules import evaluate_proposals_for_state

        results = evaluate_proposals_for_state(
            GameState((PlayerState("p1"),), (), "p1"),
            CardCatalog(()),
            RuleRegistry(),
            (ActionProposal("known", "p1"), object()),
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].status, DecisionStatus.UNKNOWN)

    def test_duplicate_checker_registration_is_rejected(self):
        registry = RuleRegistry()
        checker = lambda state, action: RuleDecision(DecisionStatus.UNKNOWN, "pending")
        registry.register("x", checker, "official reference")
        with self.assertRaises(ValueError):
            registry.register("x", checker, "official reference")


if __name__ == "__main__":
    unittest.main()

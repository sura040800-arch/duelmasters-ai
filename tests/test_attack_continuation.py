import unittest

from duelmasters_ai.rules.attack_continuation import (
    AttackContinuation,
    AttackContinuationPhase,
)
from duelmasters_ai.rules.status import DecisionStatus


class AttackContinuationTests(unittest.TestCase):
    def setUp(self):
        self.attack = AttackContinuation("attacker-1")

    def test_verified_creature_remains_attacking(self):
        state, decision = self.attack.observe_attacker_creature_status(
            True, status_verified=True
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(state.phase, AttackContinuationPhase.ATTACKING)

    def test_losing_creature_type_cancels_attack(self):
        state, decision = self.attack.observe_attacker_creature_status(
            False, status_verified=True
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(state.phase, AttackContinuationPhase.CANCELLED_WAITING_EFFECTS)

    def test_becoming_creature_again_does_not_resume_cancelled_attack(self):
        cancelled, _ = self.attack.observe_attacker_creature_status(
            False, status_verified=True
        )
        unchanged, decision = cancelled.observe_attacker_creature_status(
            True, status_verified=True
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, cancelled)
        self.assertEqual(unchanged.phase, AttackContinuationPhase.CANCELLED_WAITING_EFFECTS)

    def test_waiting_effects_must_resolve_before_attack_end(self):
        cancelled, _ = self.attack.observe_attacker_creature_status(
            False, status_verified=True
        )
        unchanged, decision = cancelled.resolve_cancelled_attack_effects(
            all_waiting_effects_resolved=False
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, cancelled)

    def test_all_waiting_effects_resolved_moves_to_attack_end(self):
        cancelled, _ = self.attack.observe_attacker_creature_status(
            False, status_verified=True
        )
        state, decision = cancelled.resolve_cancelled_attack_effects(
            all_waiting_effects_resolved=True
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(state.phase, AttackContinuationPhase.ATTACK_END)

    def test_attack_end_step_must_finish_before_completion(self):
        cancelled, _ = self.attack.observe_attacker_creature_status(
            False, status_verified=True
        )
        at_end, _ = cancelled.resolve_cancelled_attack_effects(
            all_waiting_effects_resolved=True
        )
        unchanged, decision = at_end.complete_attack_end_step(
            attack_end_step_resolved=False
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, at_end)
        completed, decision = at_end.complete_attack_end_step(
            attack_end_step_resolved=True
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(completed.phase, AttackContinuationPhase.COMPLETE)

    def test_unverified_or_malformed_characteristics_fail_closed(self):
        unchanged, decision = self.attack.observe_attacker_creature_status(
            False, status_verified=False
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, self.attack)
        unchanged, decision = self.attack.observe_attacker_creature_status(
            0, status_verified=True
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, self.attack)


if __name__ == "__main__":
    unittest.main()

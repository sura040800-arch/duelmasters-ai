import unittest

from duelmasters_ai.rules.attack_declaration import AttackDeclaration, AttackPhase
from duelmasters_ai.rules.status import DecisionStatus


class AttackDeclarationTests(unittest.TestCase):
    def test_cannot_skip_when_forced_attacker_remains(self):
        flow = AttackDeclaration()
        next_flow, decision = flow.select_attacker(
            None, eligibility_verified=True,
            forced_attackers_remaining=("forced",))
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)

    def test_no_attacker_skips_remaining_substeps(self):
        flow = AttackDeclaration()
        flow, decision = flow.select_attacker(None, eligibility_verified=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, AttackPhase.SKIPPED)

    def test_attack_requires_target_and_tapped_attacker(self):
        flow = AttackDeclaration()
        flow, _ = flow.select_attacker("attacker", eligibility_verified=True)
        unchanged, decision = flow.declare_target(
            "opponent", target_is_player=True,
            target_legality_verified=True, attacker_tapped=False)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, flow)

    def test_attack_declared_and_next_attack_waits_for_triggers(self):
        flow = AttackDeclaration()
        flow, decision = flow.select_attacker("attacker", eligibility_verified=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        flow, decision = flow.declare_target(
            "opponent", target_is_player=True,
            target_legality_verified=True, attacker_tapped=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, AttackPhase.DECLARED)
        unchanged, decision = flow.next_attack(attack_triggers_resolved=False)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, flow)

    def test_forced_attacker_is_removed_after_declaring(self):
        flow = AttackDeclaration()
        flow, _ = flow.select_attacker(
            "forced", eligibility_verified=True,
            forced_attackers_remaining=("forced",))
        flow, _ = flow.declare_target(
            "opponent", target_is_player=True,
            target_legality_verified=True, attacker_tapped=True)
        self.assertEqual(flow.forced_attackers_remaining, ())


if __name__ == "__main__":
    unittest.main()

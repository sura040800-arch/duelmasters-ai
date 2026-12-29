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
        self.assertIs(next_flow, flow)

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
        self.assertIs(unchanged, flow)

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
        self.assertIs(unchanged, flow)

    def test_cannot_select_optional_attacker_while_forced_attacker_remains(self):
        flow = AttackDeclaration()
        unchanged, decision = flow.select_attacker(
            "optional", eligibility_verified=True,
            forced_attackers_remaining=("forced",))
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(unchanged, flow)

    def test_forced_attacker_is_removed_after_declaring(self):
        flow = AttackDeclaration()
        flow, _ = flow.select_attacker(
            "forced", eligibility_verified=True,
            forced_attackers_remaining=("forced",))
        flow, _ = flow.declare_target(
            "opponent", target_is_player=True,
            target_legality_verified=True, attacker_tapped=True)
        self.assertEqual(flow.forced_attackers_remaining, ())

    def test_truthy_non_boolean_attacker_evidence_fails_closed(self):
        flow = AttackDeclaration()
        for value in (1, "yes", None, False):
            unchanged, decision = flow.select_attacker(
                "attacker", eligibility_verified=value)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)
        advanced, decision = flow.select_attacker(
            "attacker", eligibility_verified=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(advanced.phase, AttackPhase.DECLARE_TARGET)

    def test_non_boolean_target_evidence_fails_closed_without_mutation(self):
        flow, _ = AttackDeclaration().select_attacker(
            "attacker", eligibility_verified=True)
        cases = (
            {"target_legality_verified": 1, "attacker_tapped": True},
            {"target_legality_verified": "yes", "attacker_tapped": True},
            {"target_legality_verified": None, "attacker_tapped": True},
            {"target_legality_verified": True, "attacker_tapped": 1},
            {"target_legality_verified": True, "attacker_tapped": "yes"},
            {"target_legality_verified": True, "attacker_tapped": None},
            {"target_legality_verified": False, "attacker_tapped": True},
        )
        for values in cases:
            unchanged, decision = flow.declare_target(
                "opponent", target_is_player=True, **values)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)
        advanced, decision = flow.declare_target(
            "opponent", target_is_player=True,
            target_legality_verified=True, attacker_tapped=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(advanced.phase, AttackPhase.DECLARED)

    def test_non_boolean_attack_trigger_acknowledgement_fails_closed(self):
        flow = AttackDeclaration()
        flow, _ = flow.select_attacker("attacker", eligibility_verified=True)
        flow, _ = flow.declare_target(
            "opponent", target_is_player=True,
            target_legality_verified=True, attacker_tapped=True)
        for value in (1, "yes", None, False):
            unchanged, decision = flow.next_attack(attack_triggers_resolved=value)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)
        advanced, decision = flow.next_attack(attack_triggers_resolved=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(advanced.phase, AttackPhase.SELECT_ATTACKER)

    def test_malformed_forced_attacker_collections_fail_closed_without_mutation(self):
        flow = AttackDeclaration()
        cases = (None, 1, ["forced"], ("",), (None,), (1,), ("forced", ""))
        for value in cases:
            with self.subTest(value=value):
                unchanged, decision = flow.select_attacker(
                    "attacker", eligibility_verified=True,
                    forced_attackers_remaining=value)
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)

    def test_forced_attacker_collection_must_be_tuple_before_duplicate_check(self):
        flow = AttackDeclaration()
        unchanged, decision = flow.select_attacker(
            "attacker", eligibility_verified=True,
            forced_attackers_remaining=["forced", "forced"])
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(unchanged, flow)


if __name__ == "__main__":
    unittest.main()

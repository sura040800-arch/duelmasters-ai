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

    def test_forced_attacker_is_removed_only_after_successful_target_declaration(self):
        flow = AttackDeclaration()
        flow, decision = flow.select_attacker(
            "forced", eligibility_verified=True,
            forced_attackers_remaining=("forced", "other"))
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        unchanged, decision = flow.declare_target(
            "opponent", target_is_player=True,
            target_legality_verified=True, attacker_tapped=False)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(unchanged, flow)
        self.assertEqual(unchanged.forced_attackers_remaining, ("forced", "other"))
        flow, decision = flow.declare_target(
            "opponent", target_is_player=True,
            target_legality_verified=True, attacker_tapped=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.forced_attackers_remaining, ("other",))

    def test_cannot_select_unlisted_attacker_when_forced_attacker_remains(self):
        flow = AttackDeclaration()
        unchanged, decision = flow.select_attacker(
            "other", eligibility_verified=True,
            forced_attackers_remaining=("forced",))
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(unchanged, flow)

    def test_can_select_any_eligible_attacker_when_no_forced_attacker_remains(self):
        flow = AttackDeclaration()
        next_flow, decision = flow.select_attacker(
            "other", eligibility_verified=True,
            forced_attackers_remaining=())
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(next_flow.attacker_id, "other")

    def test_malformed_or_duplicate_forced_attacker_ids_are_rejected(self):
        flow = AttackDeclaration()
        for forced in (("forced", "forced"), ("",), (1,), ["forced"]):
            with self.subTest(forced=forced):
                unchanged, decision = flow.select_attacker(
                    "forced", eligibility_verified=True,
                    forced_attackers_remaining=forced)
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)

    def test_non_boolean_eligibility_is_rejected(self):
        flow = AttackDeclaration()
        for value in (1, "yes", None, False):
            with self.subTest(value=value):
                unchanged, decision = flow.select_attacker(
                    "attacker", eligibility_verified=value)
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)

    def test_target_inputs_require_exact_types_and_preserve_declaration(self):
        flow = AttackDeclaration()
        flow, _ = flow.select_attacker("attacker", eligibility_verified=True)
        invalid = (
            (1, True, True, True),
            ("opponent", 1, True, True),
            ("opponent", True, 1, True),
            ("opponent", True, True, 1),
            ("opponent", True, "yes", True),
            ("opponent", True, True, "yes"),
        )
        for target_id, is_player, verified, tapped in invalid:
            with self.subTest(target_id=target_id, is_player=is_player,
                              verified=verified, tapped=tapped):
                unchanged, decision = flow.declare_target(
                    target_id, target_is_player=is_player,
                    target_legality_verified=verified, attacker_tapped=tapped)
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)

    def test_next_attack_requires_exact_trigger_completion_boolean(self):
        flow = AttackDeclaration()
        flow, _ = flow.select_attacker("attacker", eligibility_verified=True)
        flow, _ = flow.declare_target(
            "opponent", target_is_player=True,
            target_legality_verified=True, attacker_tapped=True)
        for value in (1, "yes", None, False):
            with self.subTest(value=value):
                unchanged, decision = flow.next_attack(
                    attack_triggers_resolved=value)
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)

    def test_forged_internal_attacker_or_forced_list_is_unknown_unchanged(self):
        invalid_states = (
            AttackDeclaration(AttackPhase.DECLARE_TARGET, attacker_id=""),
            AttackDeclaration(AttackPhase.DECLARE_TARGET, attacker_id=1),
            AttackDeclaration(AttackPhase.DECLARE_TARGET, attacker_id="attacker",
                              forced_attackers_remaining=["forced"]),
            AttackDeclaration(AttackPhase.DECLARE_TARGET, attacker_id="attacker",
                              forced_attackers_remaining=("forced", "forced")),
            AttackDeclaration(AttackPhase.DECLARE_TARGET, attacker_id="attacker",
                              forced_attackers_remaining=(1,)),
        )
        for flow in invalid_states:
            with self.subTest(flow=flow):
                unchanged, decision = flow.declare_target(
                    "opponent", target_is_player=True,
                    target_legality_verified=True, attacker_tapped=True)
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)


    def test_next_attack_rejects_malformed_forced_queue_without_mutation(self):
        invalid_flows = (
            AttackDeclaration(
                AttackPhase.DECLARED,
                attacker_id="attacker",
                target_id="opponent",
                target_is_player=True,
                forced_attackers_remaining=["forced"],
            ),
            AttackDeclaration(
                AttackPhase.DECLARED,
                attacker_id="attacker",
                target_id="opponent",
                target_is_player=True,
                forced_attackers_remaining=("forced", "forced"),
            ),
            AttackDeclaration(
                AttackPhase.DECLARED,
                attacker_id="attacker",
                target_id="opponent",
                target_is_player=True,
                forced_attackers_remaining=(1,),
            ),
        )
        for flow in invalid_flows:
            with self.subTest(flow=flow):
                unchanged, decision = flow.next_attack(attack_triggers_resolved=True)
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)


if __name__ == "__main__":
    unittest.main()

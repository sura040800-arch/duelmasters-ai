import unittest

import duelmasters_ai.rules.block_flow as block_flow_module
from duelmasters_ai.rules.block_flow import BlockFlow, BlockPhase, SOURCE
from duelmasters_ai.rules.status import DecisionStatus


class BlockFlowTests(unittest.TestCase):
    def test_flow_is_explicitly_non_authoritative_for_live_game_legality(self):
        self.assertIn("non-authoritative sequencing adapter", block_flow_module.__doc__)
        self.assertIn("cannot authorize live-game", block_flow_module.__doc__)
        self.assertIn("integration-owned, state/event-bound evidence issuer", block_flow_module.__doc__)

    def test_source_tracks_current_official_rules_version(self):
        self.assertIn("Ver.1.55", SOURCE)
        self.assertIn("507.1-507.2c", SOURCE)

    def test_forced_blockers_must_all_be_selected(self):
        flow = BlockFlow("attacker")
        next_flow, decision = flow.select_blockers(
            ("blocker-a",), eligibility_verified=True,
            forced_ids=("blocker-a", "blocker-b"))
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)

    def test_multiple_blocker_abilities_last_blocker_is_final(self):
        flow = BlockFlow("attacker")
        flow, decision = flow.select_blockers(
            ("a", "b"), eligibility_verified=True, forced_ids=())
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        flow, _ = flow.resolve_selected_ability(
            "a", resolution_confirmed=True, target_changed_to="a",
            target_change_is_blocker=True)
        flow, _ = flow.resolve_selected_ability(
            "b", resolution_confirmed=True, target_changed_to="b",
            target_change_is_blocker=True)
        self.assertEqual(flow.phase, BlockPhase.COMPLETE)
        self.assertEqual(flow.final_target_id, "b")
        self.assertTrue(flow.blocked)

    def test_last_guardman_redirect_is_not_a_block(self):
        flow = BlockFlow("attacker")
        flow, _ = flow.select_blockers(
            ("blocker", "guard"), eligibility_verified=True, forced_ids=())
        flow, _ = flow.resolve_selected_ability(
            "blocker", resolution_confirmed=True, target_changed_to="blocker",
            target_change_is_blocker=True)
        flow, _ = flow.resolve_selected_ability(
            "guard", resolution_confirmed=True, target_changed_to="guard",
            target_change_is_blocker=False)
        self.assertFalse(flow.blocked)
        self.assertEqual(flow.final_target_id, "guard")

    def test_block_remains_even_if_blocker_later_removed(self):
        flow = BlockFlow("attacker")
        flow, _ = flow.select_blockers(
            ("blocker",), eligibility_verified=True, forced_ids=())
        flow, _ = flow.resolve_selected_ability(
            "blocker", resolution_confirmed=True, target_changed_to="blocker",
            target_change_is_blocker=True)
        self.assertTrue(flow.blocked)

    def test_no_blockers_means_unblocked(self):
        flow = BlockFlow("attacker")
        flow, decision = flow.select_blockers(
            (), eligibility_verified=True, forced_ids=())
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, BlockPhase.COMPLETE)
        self.assertFalse(flow.blocked)

    def test_malformed_selection_ids_return_unknown_without_mutation(self):
        flow = BlockFlow("attacker")
        for selected, forced in ((["blocker"], ()), ((1,), ()), (("blocker",), ["blocker"]), (("blocker",), (1,))):
            unchanged, decision = flow.select_blockers(
                selected, eligibility_verified=True, forced_ids=forced
            )
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)

    def test_malformed_target_result_returns_unknown_without_mutation(self):
        flow = BlockFlow("attacker")
        flow, _ = flow.select_blockers(
            ("blocker",), eligibility_verified=True, forced_ids=()
        )
        for target, is_blocker in ((1, False), ("", False), (None, 1), (None, True)):
            unchanged, decision = flow.resolve_selected_ability(
                "blocker", resolution_confirmed=True,
                target_changed_to=target, target_change_is_blocker=is_blocker
            )
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)

    def test_non_boolean_resolution_confirmation_returns_unknown_without_mutation(self):
        flow = BlockFlow("attacker")
        flow, _ = flow.select_blockers(
            ("blocker",), eligibility_verified=True, forced_ids=()
        )
        for confirmed in (1, "yes", object()):
            unchanged, decision = flow.resolve_selected_ability(
                "blocker", resolution_confirmed=confirmed,
                target_changed_to="blocker", target_change_is_blocker=True
            )
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)

    def test_malformed_creature_id_returns_unknown_without_mutation(self):
        flow = BlockFlow("attacker")
        flow, _ = flow.select_blockers(
            ("blocker",), eligibility_verified=True, forced_ids=()
        )
        for creature_id in ("", "  ", 1, None, []):
            unchanged, decision = flow.resolve_selected_ability(
                creature_id, resolution_confirmed=True,
                target_changed_to="blocker", target_change_is_blocker=True
            )
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)

    def test_non_boolean_eligibility_verification_returns_unknown_without_mutation(self):
        flow = BlockFlow("attacker")
        for verified in (False, 1, "yes", None):
            unchanged, decision = flow.select_blockers(
                ("blocker",), eligibility_verified=verified, forced_ids=()
            )
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)

    def test_true_eligibility_verification_allows_valid_selection(self):
        flow = BlockFlow("attacker")
        next_flow, decision = flow.select_blockers(
            ("blocker",), eligibility_verified=True, forced_ids=()
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertIsNot(next_flow, flow)
        self.assertEqual(next_flow.phase, BlockPhase.RESOLVE)
        self.assertEqual(next_flow.selected_ids, ("blocker",))

    def test_non_boolean_completion_confirmation_returns_unknown_without_mutation(self):
        flow = BlockFlow("attacker")
        flow, decision = flow.select_blockers(
            (), eligibility_verified=True, forced_ids=()
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        for confirmed in (False, 1, "yes", None):
            unchanged, decision = flow.confirm_block_status(
                all_abilities_resolved=confirmed
            )
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)

    def test_missing_completion_confirmation_returns_unknown_without_mutation(self):
        flow = BlockFlow("attacker")
        flow, _ = flow.select_blockers(
            (), eligibility_verified=True, forced_ids=()
        )
        unchanged, decision = flow.confirm_block_status()
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(unchanged, flow)

    def test_true_completion_confirmation_is_legal_without_replacing_flow(self):
        flow = BlockFlow("attacker")
        flow, _ = flow.select_blockers(
            (), eligibility_verified=True, forced_ids=()
        )
        unchanged, decision = flow.confirm_block_status(
            all_abilities_resolved=True
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertIs(unchanged, flow)


if __name__ == "__main__":
    unittest.main()

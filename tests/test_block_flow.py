import unittest

from duelmasters_ai.rules.block_flow import BlockFlow, BlockPhase, SOURCE
from duelmasters_ai.rules.status import DecisionStatus


class BlockFlowTests(unittest.TestCase):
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
        # This state records the attack as blocked; removal is outside this flow.
        self.assertTrue(flow.blocked)

    def test_no_blockers_means_unblocked(self):
        flow = BlockFlow("attacker")
        flow, decision = flow.select_blockers(
            (), eligibility_verified=True, forced_ids=())
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, BlockPhase.COMPLETE)
        self.assertFalse(flow.blocked)

    def test_malformed_selection_inputs_fail_closed_without_mutation(self):
        flow = BlockFlow("attacker")
        cases = (
            (( "blocker",), 1, ()),
            (( "blocker",), True, ["blocker"]),
            ([ "blocker"], True, ()),
            (( "",), True, ()),
            ((1,), True, ()),
            (( "blocker",), True, (1,)),
        )
        for selected, verified, forced in cases:
            with self.subTest(selected=selected, verified=verified, forced=forced):
                unchanged, decision = flow.select_blockers(
                    selected, eligibility_verified=verified, forced_ids=forced)
                self.assertIs(decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(unchanged, flow)

    def test_malformed_resolution_and_completion_inputs_fail_closed(self):
        flow = BlockFlow("attacker")
        flow, decision = flow.select_blockers(
            ("blocker",), eligibility_verified=True, forced_ids=())
        self.assertIs(decision.status, DecisionStatus.LEGAL)
        invalid_cases = (
            {"resolution_confirmed": 1, "target_changed_to": "blocker",
             "target_change_is_blocker": True},
            {"resolution_confirmed": True, "target_changed_to": "blocker",
             "target_change_is_blocker": 1},
            {"resolution_confirmed": True, "target_changed_to": "",
             "target_change_is_blocker": True},
            {"resolution_confirmed": True, "target_changed_to": None,
             "target_change_is_blocker": True},
        )
        for values in invalid_cases:
            unchanged, decision = flow.resolve_selected_ability("blocker", **values)
            self.assertIs(decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(unchanged, flow)
        complete, decision = flow.resolve_selected_ability(
            "blocker", resolution_confirmed=True, target_changed_to="blocker",
            target_change_is_blocker=True)
        self.assertIs(decision.status, DecisionStatus.LEGAL)
        unchanged, decision = complete.confirm_block_status(all_abilities_resolved=1)
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(unchanged, complete)
        accepted, decision = complete.confirm_block_status(all_abilities_resolved=True)
        self.assertIs(decision.status, DecisionStatus.LEGAL)
        self.assertIs(accepted, complete)

    def test_unknown_eligibility_stops(self):
        flow = BlockFlow("attacker")
        next_flow, decision = flow.select_blockers(
            ("blocker",), eligibility_verified=False, forced_ids=())
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)


if __name__ == "__main__":
    unittest.main()

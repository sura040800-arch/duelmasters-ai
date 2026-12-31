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
        self.assertTrue(flow.blocked)

    def test_no_blockers_means_unblocked(self):
        flow = BlockFlow("attacker")
        flow, decision = flow.select_blockers(
            (), eligibility_verified=True, forced_ids=())
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, BlockPhase.COMPLETE)
        self.assertFalse(flow.blocked)

    def test_unknown_eligibility_stops(self):
        flow = BlockFlow("attacker")
        next_flow, decision = flow.select_blockers(
            ("blocker",), eligibility_verified=False, forced_ids=())
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)

    def test_truthy_non_boolean_eligibility_is_rejected_unchanged(self):
        flow = BlockFlow("attacker")
        for value in (1, "yes", None):
            unchanged, decision = flow.select_blockers(
                ("blocker",), eligibility_verified=value, forced_ids=())
            self.assertIs(unchanged, flow)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)

    def test_malformed_or_duplicate_ids_are_rejected_unchanged(self):
        flow = BlockFlow("attacker")
        for selected, forced in ((["a"], ()), (("a", "a"), ()),
                                 (("a",), ("a", "a")), (("",), ())):
            unchanged, decision = flow.select_blockers(
                selected, eligibility_verified=True, forced_ids=forced)
            self.assertIs(unchanged, flow)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)

    def test_resolution_acknowledgements_require_exact_types(self):
        flow, _ = BlockFlow("attacker").select_blockers(
            ("blocker",), eligibility_verified=True, forced_ids=())
        cases = (
            {"resolution_confirmed": 1, "target_changed_to": "blocker",
             "target_change_is_blocker": True},
            {"resolution_confirmed": True, "target_changed_to": "blocker",
             "target_change_is_blocker": 1},
            {"resolution_confirmed": True, "target_changed_to": 7,
             "target_change_is_blocker": True},
            {"resolution_confirmed": True, "target_changed_to": "other",
             "target_change_is_blocker": True},
            {"resolution_confirmed": True, "target_changed_to": None,
             "target_change_is_blocker": True},
        )
        for kwargs in cases:
            unchanged, decision = flow.resolve_selected_ability("blocker", **kwargs)
            self.assertIs(unchanged, flow)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)

    def test_resolution_rejects_string_subclasses_unchanged(self):
        class StringSubclass(str):
            pass

        flow, _ = BlockFlow("attacker").select_blockers(
            ("blocker",), eligibility_verified=True, forced_ids=())
        cases = (
            {"creature_id": StringSubclass("blocker"),
             "resolution_confirmed": True, "target_changed_to": "blocker",
             "target_change_is_blocker": True},
            {"creature_id": "blocker",
             "resolution_confirmed": True, "target_changed_to": StringSubclass("blocker"),
             "target_change_is_blocker": True},
        )
        for case in cases:
            creature_id = case.pop("creature_id")
            unchanged, decision = flow.resolve_selected_ability(creature_id, **case)
            self.assertIs(unchanged, flow)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)

    def test_completion_acknowledgement_requires_exact_boolean(self):
        flow, _ = BlockFlow("attacker").select_blockers(
            (), eligibility_verified=True, forced_ids=())
        unchanged, decision = flow.confirm_block_status(all_abilities_resolved=1)
        self.assertIs(unchanged, flow)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)

    def test_tuple_subclasses_are_rejected_as_untrusted_input_containers(self):
        class TupleSubclass(tuple):
            pass

        flow = BlockFlow("attacker")
        for selected, forced in (
            (TupleSubclass(("blocker",)), ()),
            (("blocker",), TupleSubclass(())),
        ):
            unchanged, decision = flow.select_blockers(
                selected, eligibility_verified=True, forced_ids=forced)
            self.assertIs(unchanged, flow)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)

    def test_non_exact_attacker_id_type_is_rejected_unchanged(self):
        flow = BlockFlow(True)
        unchanged, decision = flow.select_blockers(
            (), eligibility_verified=True, forced_ids=())
        self.assertIs(unchanged, flow)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)


if __name__ == "__main__":
    unittest.main()

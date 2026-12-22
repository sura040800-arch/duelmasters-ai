import unittest

from duelmasters_ai.rules import (
    DecisionStatus,
    ReplacementCandidate,
    ReplacementEvent,
    ReplacementEventStatus,
    ReplacementWindow,
    MultiEventReplacementOption,
    MultiEventReplacementWindow,
)


class ReplacementEffectTests(unittest.TestCase):
    def setUp(self):
        self.window = ReplacementWindow(
            "active", "nonactive",
            ReplacementEvent("event-1", "card-1", "card leaves battle zone"),
        )

    def add(self, window, effect_id, controller):
        decision, updated = window.register_candidate(
            effect_id, controller, f"source-{effect_id}",
            applicability_verified=True,
            applicability_reference="総合ゲームルール Ver.1.55 609.8 / 公式Q&A 49913",
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        return updated

    def test_turn_player_replacement_has_priority(self):
        q = self.add(self.window, "nonactive-replacement", "nonactive")
        q = self.add(q, "active-replacement", "active")
        decision, choices = q.eligible_choices()
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(choices, ("active-replacement",))

    def test_spell_self_replacement_precedes_turn_player_replacement(self):
        decision, window = self.window.register_candidate(
            "turn-player-normal", "active", "source-normal",
            applicability_verified=True,
            applicability_reference="official card text / Ver.1.55 609.8",
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        decision, window = window.register_candidate(
            "spell-self", "nonactive", "card-1",
            applicability_verified=True,
            applicability_reference="official card text / Ver.1.55 609.8a",
            is_spell_self_replacement=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        decision, choices = window.eligible_choices()
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(choices, ("spell-self",))

    def test_spell_self_replacement_requires_same_spell_as_event_subject(self):
        decision, unchanged = self.window.register_candidate(
            "spell-self", "nonactive", "different-spell",
            applicability_verified=True,
            applicability_reference="official Ver.1.55 609.8a",
            is_spell_self_replacement=True,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, self.window)

    def test_unverified_spell_self_flag_fails_closed(self):
        decision, unchanged = self.window.register_candidate(
            "bad-flag", "active", "source",
            applicability_verified=True,
            applicability_reference="official source",
            is_spell_self_replacement="yes",
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, self.window)

    def test_same_controller_can_choose_between_multiple_replacements(self):
        q = self.add(self.window, "active-1", "active")
        q = self.add(q, "active-2", "active")
        self.assertEqual(set(q.eligible_choices()[1]), {"active-1", "active-2"})

    def test_nonactive_replacement_is_available_when_active_has_none(self):
        q = self.add(self.window, "nonactive-1", "nonactive")
        self.assertEqual(q.eligible_choices()[1], ("nonactive-1",))

    def test_unverified_applicability_fails_closed(self):
        decision, unchanged = self.window.register_candidate(
            "guess", "active", "source",
            applicability_verified=False,
            applicability_reference=None,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, self.window)

    def test_unverified_result_cannot_apply_replacement(self):
        q = self.add(self.window, "replacement", "active")
        decision, unchanged = q.apply(
            "replacement",
            replacement_outcome_verified=False,
            resulting_event_description=None,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, q)

    def test_only_one_replacement_can_apply_to_one_event(self):
        q = self.add(self.window, "replacement-1", "active")
        q = self.add(q, "replacement-2", "active")
        decision, replaced = q.apply(
            "replacement-1",
            replacement_outcome_verified=True,
            resulting_event_description="event replaced by verified alternative",
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(replaced.event.status, ReplacementEventStatus.REPLACED)
        second, unchanged = replaced.apply(
            "replacement-2",
            replacement_outcome_verified=True,
            resulting_event_description="second replacement",
        )
        self.assertEqual(second.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, replaced)

    def test_unavailable_candidate_cannot_be_selected(self):
        q = self.add(self.window, "nonactive-1", "nonactive")
        decision, unchanged = q.apply(
            "invented",
            replacement_outcome_verified=True,
            resulting_event_description="anything",
        )
        self.assertEqual(decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(unchanged, q)

    def test_separate_period_delimited_sentences_are_separate_events(self):
        # Rule 609.8: each period-delimited sentence unit is a distinct
        # event. The caller must identify each unit; card-text parsing and
        # sentence splitting are not implemented by this module.
        first = self.add(self.window, "first-sentence-replacement", "active")
        decision, first_done = first.apply(
            "first-sentence-replacement",
            replacement_outcome_verified=True,
            resulting_event_description="first sentence event replaced",
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)

        second_window = ReplacementWindow(
            "active", "nonactive",
            ReplacementEvent("event-1-sentence-2", "card-1", "second sentence event"),
        )
        second = self.add(second_window, "second-sentence-replacement", "active")
        decision, second_done = second.apply(
            "second-sentence-replacement",
            replacement_outcome_verified=True,
            resulting_event_description="second sentence event replaced",
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(first_done.event.status, ReplacementEventStatus.REPLACED)
        self.assertEqual(second_done.event.status, ReplacementEventStatus.REPLACED)

    def test_event_can_complete_without_replacement(self):
        decision, completed = self.window.complete_unreplaced_event()
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(completed.event.status, ReplacementEventStatus.COMPLETED)


class MultiEventReplacementTests(unittest.TestCase):
    def setUp(self):
        self.options = (
            MultiEventReplacementOption("event-a", ReplacementCandidate("tp-a", "active", "src-a", "official 609.9")),
            MultiEventReplacementOption("event-b", ReplacementCandidate("tp-b", "active", "src-b", "official 609.9")),
            MultiEventReplacementOption("event-c", ReplacementCandidate("ntp-c", "nonactive", "src-c", "official 609.9")),
            MultiEventReplacementOption("event-a", ReplacementCandidate("ntp-a", "nonactive", "src-d", "official 609.9")),
            MultiEventReplacementOption("event-b", ReplacementCandidate("ntp-b", "nonactive", "src-e", "official 609.9")),
            MultiEventReplacementOption("event-c", ReplacementCandidate("tp-c", "active", "src-f", "official 609.9"),
                                         ("card-1", "card-2"), True),
        )
        self.window = MultiEventReplacementWindow("active", "nonactive",
                                                   ("event-a", "event-b", "event-c"), self.options)

    def test_turn_player_must_choose_before_non_turn_player(self):
        decision, unchanged = self.window.assign_non_turn_player("event-a", "ntp-a")
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, self.window)

    def test_both_players_choose_in_order_and_plan_is_not_applied(self):
        d, q = self.window.assign_turn_player("event-a", "tp-a")
        self.assertEqual(d.status, DecisionStatus.LEGAL)
        d, q = q.lock_turn_player()
        self.assertEqual(d.status, DecisionStatus.LEGAL)
        d, q = q.assign_non_turn_player("event-b", "ntp-b")
        self.assertEqual(d.status, DecisionStatus.LEGAL)
        d, q = q.lock_non_turn_player()
        self.assertEqual(d.status, DecisionStatus.LEGAL)
        d, plan = q.finalize()
        self.assertEqual(d.status, DecisionStatus.LEGAL)
        self.assertEqual(tuple(x.event_id for x in plan.turn_player_assignments), ("event-a",))
        self.assertEqual(tuple(x.event_id for x in plan.non_turn_player_assignments), ("event-b",))

    def test_same_event_cannot_be_assigned_twice(self):
        _, q = self.window.assign_turn_player("event-a", "tp-a")
        _, q = q.lock_turn_player()
        d, unchanged = q.assign_non_turn_player("event-a", "ntp-a")
        self.assertEqual(d.status, DecisionStatus.ILLEGAL)
        self.assertEqual(unchanged, q)

    def test_multi_event_609_8a_self_replacement_is_allowed_when_identity_matches(self):
        options = self.options + (
            MultiEventReplacementOption(
                "event-a",
                ReplacementCandidate(
                    "spell-self", "nonactive", "spell-card", "official 609.8a",
                    is_spell_self_replacement=True,
                ),
                event_subject_instance_id="spell-card",
            ),
        )
        window = MultiEventReplacementWindow(
            "active", "nonactive", ("event-a", "event-b", "event-c"), options
        )
        decision, updated = window.assign_turn_player("event-a", "spell-self")
        self.assertEqual(decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(updated, window)
        # 609.9a still requires the turn player to make their decision first;
        # the non-turn player's 609.8a choice is available after that lock.
        decision, updated = window.lock_turn_player()
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        decision, updated = updated.assign_non_turn_player("event-a", "spell-self")
        self.assertEqual(decision.status, DecisionStatus.LEGAL)

    def test_multi_event_609_8a_rejects_normal_replacement_when_self_replacement_exists(self):
        options = self.options + (
            MultiEventReplacementOption(
                "event-a",
                ReplacementCandidate(
                    "spell-self", "nonactive", "spell-card", "official 609.8a",
                    is_spell_self_replacement=True,
                ),
                event_subject_instance_id="spell-card",
            ),
        )
        window = MultiEventReplacementWindow(
            "active", "nonactive", ("event-a", "event-b", "event-c"), options
        )
        decision, updated = window.assign_turn_player("event-a", "tp-a")
        self.assertEqual(decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(updated, window)

    def test_multi_event_609_8a_identity_mismatch_fails_closed(self):
        options = self.options + (
            MultiEventReplacementOption(
                "event-a",
                ReplacementCandidate(
                    "spell-self", "nonactive", "spell-card", "official 609.8a",
                    is_spell_self_replacement=True,
                ),
                event_subject_instance_id="different-card",
            ),
        )
        window = MultiEventReplacementWindow(
            "active", "nonactive", ("event-a", "event-b", "event-c"), options
        )
        decision, updated = window.assign_turn_player("event-a", "tp-a")
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(updated, window)

    def test_multi_event_replacement_fails_closed_when_609_8a_identity_is_unavailable(self):
        options = self.options + (
            MultiEventReplacementOption(
                "event-a",
                ReplacementCandidate(
                    "spell-self", "nonactive", "spell-card", "official 609.8a",
                    is_spell_self_replacement=True,
                ),
            ),
        )
        q = MultiEventReplacementWindow(
            "active", "nonactive", ("event-a", "event-b", "event-c"), options
        )
        decision, unchanged = q.assign_turn_player("event-a", "tp-a")
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, q)

    def test_finalize_rejects_forged_assignment_when_609_8a_identity_is_unavailable(self):
        from duelmasters_ai.rules import MultiEventReplacementAssignment

        options = self.options + (
            MultiEventReplacementOption(
                "event-a",
                ReplacementCandidate(
                    "spell-self", "nonactive", "spell-card", "official 609.8a",
                    is_spell_self_replacement=True,
                ),
            ),
        )
        forged = MultiEventReplacementWindow(
            "active", "nonactive", ("event-a", "event-b", "event-c"), options,
            turn_player_assignments=(
                MultiEventReplacementAssignment("event-a", "tp-a"),
            ),
            turn_player_locked=True, non_turn_player_locked=True,
        )
        decision, plan = forged.finalize()
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(plan)

    def test_609_9b_prevents_reselecting_card(self):
        _, q = self.window.assign_turn_player("event-c", "tp-c", ("card-1",))
        d, unchanged = q.assign_turn_player("event-c", "tp-c", ("card-2",))
        self.assertEqual(d.status, DecisionStatus.ILLEGAL)  # event already assigned
        self.assertEqual(unchanged, q)

    def test_609_9b_prevents_card_reuse_across_different_events(self):
        options = self.options + (
            MultiEventReplacementOption("event-b", ReplacementCandidate("tp-b-select", "active", "src-g", "official 609.9"),
                                         ("card-1", "card-2"), True),
        )
        q = MultiEventReplacementWindow("active", "nonactive", ("event-a", "event-b", "event-c"), options)
        _, q = q.assign_turn_player("event-c", "tp-c", ("card-1",))
        d, unchanged = q.assign_turn_player("event-b", "tp-b-select", ("card-1",))
        self.assertEqual(d.status, DecisionStatus.ILLEGAL)
        self.assertEqual(unchanged, q)

    def test_finalize_requires_both_players_locked(self):
        d, plan = self.window.finalize()
        self.assertEqual(d.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(plan)

    def test_turn_player_cannot_assign_after_its_lock_even_before_other_player_locks(self):
        _, q = self.window.assign_turn_player("event-a", "tp-a")
        _, q = q.lock_turn_player()
        decision, unchanged = q.assign_turn_player("event-c", "tp-c", ("card-1",))
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, q)

    def test_turn_player_cannot_assign_after_both_players_locked(self):
        _, q = self.window.assign_turn_player("event-a", "tp-a")
        _, q = q.lock_turn_player()
        _, q = q.assign_non_turn_player("event-b", "ntp-b")
        _, q = q.lock_non_turn_player()
        decision, unchanged = q.assign_turn_player("event-c", "tp-c", ("card-1",))
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, q)

    def test_non_turn_player_cannot_assign_after_its_lock(self):
        _, q = self.window.assign_turn_player("event-a", "tp-a")
        _, q = q.lock_turn_player()
        _, q = q.assign_non_turn_player("event-b", "ntp-b")
        _, q = q.lock_non_turn_player()
        decision, unchanged = q.assign_non_turn_player("event-c", "ntp-c")
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, q)

    def test_finalize_revalidates_forged_assignments(self):
        from duelmasters_ai.rules import MultiEventReplacementAssignment

        forged = MultiEventReplacementWindow(
            "active", "nonactive", ("event-a", "event-b", "event-c"), self.options,
            turn_player_assignments=(
                MultiEventReplacementAssignment("event-a", "ntp-a"),
            ),
            turn_player_locked=True, non_turn_player_locked=True,
        )
        decision, plan = forged.finalize()
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(plan)

    def test_finalize_rejects_reused_selected_card_even_if_window_was_constructed_directly(self):
        from duelmasters_ai.rules import MultiEventReplacementAssignment

        options = self.options + (
            MultiEventReplacementOption(
                "event-b",
                ReplacementCandidate("tp-b-select", "active", "src-g", "official 609.9"),
                ("card-1", "card-2"), True,
            ),
        )
        forged = MultiEventReplacementWindow(
            "active", "nonactive", ("event-a", "event-b", "event-c"), options,
            turn_player_assignments=(
                MultiEventReplacementAssignment("event-c", "tp-c", ("card-1",)),
                MultiEventReplacementAssignment("event-b", "tp-b-select", ("card-1",)),
            ),
            turn_player_locked=True, non_turn_player_locked=True,
        )
        decision, plan = forged.finalize()
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(plan)

    def test_finalize_rejects_cards_on_option_without_card_selection(self):
        from duelmasters_ai.rules import MultiEventReplacementAssignment

        forged = MultiEventReplacementWindow(
            "active", "nonactive", ("event-a", "event-b", "event-c"), self.options,
            turn_player_assignments=(
                MultiEventReplacementAssignment("event-a", "tp-a", ("card-1",)),
            ),
            turn_player_locked=True, non_turn_player_locked=True,
        )
        decision, plan = forged.finalize()
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(plan)

    def test_finalize_rejects_malformed_assignment_container_without_raising(self):
        forged = object.__new__(MultiEventReplacementWindow)
        object.__setattr__(forged, "turn_player_id", "active")
        object.__setattr__(forged, "non_turn_player_id", "nonactive")
        object.__setattr__(forged, "event_ids", ("event-a",))
        object.__setattr__(forged, "options", ())
        object.__setattr__(forged, "turn_player_assignments", None)
        object.__setattr__(forged, "non_turn_player_assignments", ())
        object.__setattr__(forged, "turn_player_locked", True)
        object.__setattr__(forged, "non_turn_player_locked", True)
        decision, plan = forged.finalize()
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(plan)

    def test_finalize_rejects_malformed_option_without_raising(self):
        forged = object.__new__(MultiEventReplacementWindow)
        object.__setattr__(forged, "turn_player_id", "active")
        object.__setattr__(forged, "non_turn_player_id", "nonactive")
        object.__setattr__(forged, "event_ids", ("event-a",))
        object.__setattr__(forged, "options", (object(),))
        object.__setattr__(forged, "turn_player_assignments", ())
        object.__setattr__(forged, "non_turn_player_assignments", ())
        object.__setattr__(forged, "turn_player_locked", True)
        object.__setattr__(forged, "non_turn_player_locked", True)
        decision, plan = forged.finalize()
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(plan)


    def test_finalize_rejects_non_boolean_spell_self_replacement_flag(self):
        from duelmasters_ai.rules import MultiEventReplacementAssignment

        option = MultiEventReplacementOption(
            "event-a",
            ReplacementCandidate(
                "spell-self", "active", "spell-card", "official 609.8a",
                is_spell_self_replacement="no",
            ),
            event_subject_instance_id="spell-card",
        )
        forged = MultiEventReplacementWindow(
            "active", "nonactive", ("event-a",), (option,),
            turn_player_assignments=(
                MultiEventReplacementAssignment("event-a", "spell-self"),
            ),
            turn_player_locked=True, non_turn_player_locked=True,
        )
        decision, plan = forged.finalize()
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(plan)


    def test_assignment_rejects_non_boolean_card_selection_flag(self):
        option = MultiEventReplacementOption(
            "event-a", ReplacementCandidate("bad", "active", "src", "official 609.9"),
            ("card-1",), "yes",
        )
        window = MultiEventReplacementWindow("active", "nonactive", ("event-a",), (option,))
        decision, unchanged = window.assign_turn_player("event-a", "bad", ("card-1",))
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, window)

    def test_finalize_rejects_malformed_card_selection_flag_on_unassigned_option(self):
        from duelmasters_ai.rules import MultiEventReplacementAssignment

        valid = self.options[0]
        malformed_unused = MultiEventReplacementOption(
            "event-b", ReplacementCandidate("bad-unused", "active", "src", "official 609.9"),
            (), "no",
        )
        forged = MultiEventReplacementWindow(
            "active", "nonactive", ("event-a", "event-b"), (valid, malformed_unused),
            turn_player_assignments=(MultiEventReplacementAssignment("event-a", "tp-a"),),
            turn_player_locked=True, non_turn_player_locked=True,
        )
        decision, plan = forged.finalize()
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(plan)


    def test_609_9b_prevents_non_turn_player_reusing_turn_players_selected_card(self):
        options = self.options + (
            MultiEventReplacementOption(
                "event-b",
                ReplacementCandidate("ntp-b-select", "nonactive", "src-h", "official 609.9"),
                ("card-1", "card-2"), True,
            ),
        )
        window = MultiEventReplacementWindow(
            "active", "nonactive", ("event-a", "event-b", "event-c"), options
        )
        decision, window = window.assign_turn_player("event-c", "tp-c", ("card-1",))
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        decision, window = window.lock_turn_player()
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        decision, unchanged = window.assign_non_turn_player(
            "event-b", "ntp-b-select", ("card-1",)
        )
        self.assertEqual(decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(unchanged, window)

        decision, window = window.assign_non_turn_player(
            "event-b", "ntp-b-select", ("card-2",)
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)


    def test_finalize_rejects_609_9b_card_reuse_between_players(self):
        from duelmasters_ai.rules import MultiEventReplacementAssignment

        options = self.options + (
            MultiEventReplacementOption(
                "event-b",
                ReplacementCandidate("ntp-b-select", "nonactive", "src-h", "official 609.9"),
                ("card-1", "card-2"), True,
            ),
        )
        forged = MultiEventReplacementWindow(
            "active", "nonactive", ("event-a", "event-b", "event-c"), options,
            turn_player_assignments=(
                MultiEventReplacementAssignment("event-c", "tp-c", ("card-1",)),
            ),
            non_turn_player_assignments=(
                MultiEventReplacementAssignment("event-b", "ntp-b-select", ("card-1",)),
            ),
            turn_player_locked=True,
            non_turn_player_locked=True,
        )
        decision, plan = forged.finalize()
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(plan)

    def test_finalize_accepts_distinct_cards_selected_by_different_players(self):
        from duelmasters_ai.rules import MultiEventReplacementAssignment

        options = self.options + (
            MultiEventReplacementOption(
                "event-b",
                ReplacementCandidate("ntp-b-select", "nonactive", "src-h", "official 609.9"),
                ("card-1", "card-2"), True,
            ),
        )
        valid = MultiEventReplacementWindow(
            "active", "nonactive", ("event-a", "event-b", "event-c"), options,
            turn_player_assignments=(
                MultiEventReplacementAssignment("event-c", "tp-c", ("card-1",)),
            ),
            non_turn_player_assignments=(
                MultiEventReplacementAssignment("event-b", "ntp-b-select", ("card-2",)),
            ),
            turn_player_locked=True,
            non_turn_player_locked=True,
        )
        decision, plan = valid.finalize()
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertIsNotNone(plan)


if __name__ == "__main__":
    unittest.main()

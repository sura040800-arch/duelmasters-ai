import unittest

from duelmasters_ai.rules import (
    DecisionStatus,
    ReplacementEvent,
    ReplacementEventStatus,
    ReplacementWindow,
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
            "spell-self", "nonactive", "resolving-spell",
            applicability_verified=True,
            applicability_reference="official card text / Ver.1.55 609.8a",
            is_spell_self_replacement=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        decision, choices = window.eligible_choices()
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(choices, ("spell-self",))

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


if __name__ == "__main__":
    unittest.main()

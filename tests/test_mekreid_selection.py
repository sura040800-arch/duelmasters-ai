import unittest

from duelmasters_ai.rules.mekreid_selection import (
    MekreidCandidate,
    MekreidSelectionPhase,
    begin_two_race_w_mekreid_selection,
)
from duelmasters_ai.rules.status import DecisionStatus


class MekreidSelectionTests(unittest.TestCase):
    def candidate(self, card_id, *, races=("アーマード",), cost=8,
                  evolution=False, source=None, legal=True, creature=True,
                  verified=True):
        return MekreidCandidate(
            card_id, races, cost, creature, evolution, legal, source, verified
        )

    def begin(self, cards):
        return begin_two_race_w_mekreid_selection(
            allowed_races=("アーマード", "アビス"),
            maximum_cost=8,
            selected_cards=tuple(cards),
        )

    def test_either_of_two_races_is_sufficient(self):
        for race in ("アーマード", "アビス"):
            state, decision = self.begin([self.candidate(race, races=(race,))])
            self.assertEqual(decision.status, DecisionStatus.LEGAL)
            self.assertEqual(state.phase, MekreidSelectionPhase.READY_TO_SUMMON)

    def test_card_with_both_races_is_not_required(self):
        state, decision = self.begin([
            self.candidate("armored", races=("アーマード",)),
            self.candidate("abyss", races=("アビス",)),
        ])
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(len(state.selected_cards), 2)

    def test_same_race_can_be_selected_twice(self):
        state, decision = self.begin([
            self.candidate("armored-1", races=("アーマード",)),
            self.candidate("armored-2", races=("アーマード",)),
        ])
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(len(state.selected_cards), 2)

    def test_evolution_source_must_exist_at_preselection(self):
        state, decision = self.begin([
            self.candidate("evo", evolution=True, source=False),
        ])
        self.assertIsNone(state)
        self.assertEqual(decision.status, DecisionStatus.ILLEGAL)

    def test_evolution_source_unknown_fails_closed(self):
        state, decision = self.begin([
            self.candidate("evo", evolution=True, source=None),
        ])
        self.assertIsNone(state)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)

    def test_verified_existing_evolution_source_allows_selection(self):
        state, decision = self.begin([
            self.candidate("evo", evolution=True, source=True),
        ])
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(state.selected_cards[0].card_instance_id, "evo")

    def test_later_summoned_card_cannot_retroactively_enable_evolution(self):
        # Both targets are validated before either is summoned. The first
        # selected creature cannot serve as a newly created source for the
        # second card's preselection legality.
        state, decision = self.begin([
            self.candidate("first", races=("アーマード",)),
            self.candidate("evo", races=("アビス",), evolution=True, source=False),
        ])
        self.assertIsNone(state)
        self.assertEqual(decision.status, DecisionStatus.ILLEGAL)

    def test_cost_limit_is_inclusive(self):
        state, decision = self.begin([self.candidate("cost-8", cost=8)])
        self.assertEqual(decision.status, DecisionStatus.LEGAL)

    def test_cost_above_limit_is_rejected(self):
        state, decision = self.begin([self.candidate("cost-9", cost=9)])
        self.assertIsNone(state)
        self.assertEqual(decision.status, DecisionStatus.ILLEGAL)

    def test_non_creature_and_otherwise_unplayable_cards_are_rejected(self):
        for card in (
            self.candidate("not-creature", creature=False),
            self.candidate("not-summonable", legal=False),
        ):
            state, decision = self.begin([card])
            self.assertIsNone(state)
            self.assertEqual(decision.status, DecisionStatus.ILLEGAL)

    def test_unverified_card_facts_fail_closed(self):
        state, decision = self.begin([self.candidate("unknown", verified=False)])
        self.assertIsNone(state)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)

    def test_all_targets_are_frozen_before_first_summon(self):
        state, decision = self.begin([
            self.candidate("first"),
            self.candidate("second", races=("アビス",)),
        ])
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(state.summoned_card_ids, ())
        self.assertEqual(len(state.selected_cards), 2)

    def test_summons_resolve_one_at_a_time_in_selected_order(self):
        state, _ = self.begin([
            self.candidate("first"),
            self.candidate("second", races=("アビス",)),
        ])
        unchanged, decision = state.confirm_next_summon("second", summon_verified=True)
        self.assertEqual(decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(unchanged, state)

        first, decision = state.confirm_next_summon("first", summon_verified=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(first.phase, MekreidSelectionPhase.SUMMONING)
        done, decision = first.confirm_next_summon("second", summon_verified=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(done.phase, MekreidSelectionPhase.COMPLETE)

    def test_unverified_summon_does_not_advance_state(self):
        state, _ = self.begin([self.candidate("first")])
        unchanged, decision = state.confirm_next_summon("first", summon_verified=False)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, state)

    def test_empty_selection_completes_without_summoning(self):
        state, decision = self.begin([])
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(state.phase, MekreidSelectionPhase.COMPLETE)


if __name__ == "__main__":
    unittest.main()

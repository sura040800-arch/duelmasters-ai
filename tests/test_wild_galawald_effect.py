import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules.discard_action import DiscardResult
from duelmasters_ai.rules.draw_process import DrawPhase, DrawProcess
from duelmasters_ai.rules.status import DecisionStatus, RuleDecision
from duelmasters_ai.rules.triggers import PendingTrigger, TriggerQueue, TriggerStatus
from duelmasters_ai.rules.replacement_effects import ReplacementWindow, ReplacementEvent
from duelmasters_ai.rules.wild_galawald_effect import (
    WildGalawaldPhase, begin_wild_galawald_resolution,
    resolve_wild_galawald_untap, resolve_wild_galawald_discard,
    choose_wild_galawald_optional_draw, finish_wild_galawald_draw,
    complete_wild_galawald_trigger, resolve_wild_galawald_discard_with_replacement_window,
    resume_wild_galawald_after_replaced_discard, apply_wild_galawald_discard_replacement,
)


class WildGalawaldEffectTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("battle", (CardInstance("wild", "wild-galawald", "p1", True),), None, kind=ZoneKind.BATTLE),
                ZoneState("p2-hand", (CardInstance("h1", "c1", "p2"),), "p2", kind=ZoneKind.HAND),
                ZoneState("p2-grave", (), "p2", kind=ZoneKind.GRAVEYARD),
            ),
            "p1",
        )
        self.pending = PendingTrigger(
            "t1", "p1", "wild",
            "公式Q&A 49942: https://dm.takaratomy.co.jp/rule/qa/49942/",
            TriggerStatus.DECLARED,
        )
        self.resolution = begin_wild_galawald_resolution(
            self.pending, controller_id="p1", opponent_id="p2",
            source_card_id="wild", trigger_declared=True,
        ).resolution

    def test_requires_matching_declared_trigger(self):
        result = begin_wild_galawald_resolution(
            self.pending, controller_id="p2", opponent_id="p1",
            source_card_id="wild", trigger_declared=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_rejects_pending_or_unrelated_trigger_even_when_caller_claims_declared(self):
        for trigger in (
            PendingTrigger("t-pending", "p1", "wild",
                           "公式Q&A 49942: https://dm.takaratomy.co.jp/rule/qa/49942/"),
            PendingTrigger("t-other", "p1", "wild", "unrelated ruling",
                           TriggerStatus.DECLARED),
        ):
            with self.subTest(trigger=trigger):
                result = begin_wild_galawald_resolution(
                    trigger, controller_id="p1", opponent_id="p2",
                    source_card_id="wild", trigger_declared=True,
                )
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_untaps_source_then_advances_even_if_already_untapped(self):
        result = resolve_wild_galawald_untap(
            self.resolution, self.state, battle_zone_id="battle",
            source_controller_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertFalse(result.game_state.zones[0].cards[0].tapped)
        self.assertEqual(result.resolution.phase, WildGalawaldPhase.OPPONENT_DISCARD)
        untapped = result.game_state
        again = resolve_wild_galawald_untap(
            self.resolution, GameState(
                self.state.players,
                (ZoneState("battle", (CardInstance("wild", "wild-galawald", "p1", False),), None, kind=ZoneKind.BATTLE),
                 *self.state.zones[1:]),
                "p1",
            ), battle_zone_id="battle", source_controller_verified=True,
        )
        self.assertEqual(again.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(again.game_state.revision, 0)

    def test_discard_is_opponents_choice_then_optional_draw(self):
        untapped = resolve_wild_galawald_untap(
            self.resolution, self.state, battle_zone_id="battle",
            source_controller_verified=True,
        )
        discarded = resolve_wild_galawald_discard(
            untapped.resolution, untapped.game_state,
            hand_zone_id="p2-hand", graveyard_zone_id="p2-grave",
            selected_card_instance_id="h1",
            effect_instruction_verified=True, zone_identities_verified=True,
            replacement_effects_checked=True, no_replacement_applies=True,
        )
        self.assertEqual(discarded.decision.status, DecisionStatus.LEGAL)
        self.assertTrue(discarded.resolution.discard_result.actually_discarded)
        self.assertEqual(discarded.resolution.phase, WildGalawaldPhase.OPTIONAL_DRAW)
        choice = choose_wild_galawald_optional_draw(discarded.resolution, choose_to_draw=True)
        self.assertEqual(choice.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(choice.resolution.draw_process.phase, DrawPhase.REPLACEMENT_CHECK)

    def test_empty_hand_skips_discard_but_still_reaches_optional_draw(self):
        untapped = resolve_wild_galawald_untap(
            self.resolution, self.state, battle_zone_id="battle",
            source_controller_verified=True,
        )
        empty_state = GameState(
            self.state.players,
            (untapped.game_state.zones[0], ZoneState("p2-hand", (), "p2", kind=ZoneKind.HAND),
             ZoneState("p2-grave", (), "p2", kind=ZoneKind.GRAVEYARD)),
            "p1",
        )
        discarded = resolve_wild_galawald_discard(
            untapped.resolution, empty_state,
            hand_zone_id="p2-hand", graveyard_zone_id="p2-grave",
            selected_card_instance_id=None,
            effect_instruction_verified=True, zone_identities_verified=True,
            replacement_effects_checked=True, no_replacement_applies=True,
        )
        self.assertEqual(discarded.decision.status, DecisionStatus.LEGAL)
        self.assertFalse(discarded.resolution.discard_result.actually_discarded)
        self.assertEqual(discarded.resolution.phase, WildGalawaldPhase.OPTIONAL_DRAW)

    def test_may_decline_draw(self):
        untapped = resolve_wild_galawald_untap(
            self.resolution, self.state, battle_zone_id="battle",
            source_controller_verified=True,
        )
        discarded = resolve_wild_galawald_discard(
            untapped.resolution, untapped.game_state,
            hand_zone_id="p2-hand", graveyard_zone_id="p2-grave",
            selected_card_instance_id="h1",
            effect_instruction_verified=True, zone_identities_verified=True,
            replacement_effects_checked=True, no_replacement_applies=True,
        )
        choice = choose_wild_galawald_optional_draw(discarded.resolution, choose_to_draw=False)
        self.assertEqual(choice.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(choice.resolution.phase, WildGalawaldPhase.COMPLETE)


    def test_trigger_is_marked_resolved_only_after_effect_completion(self):
        queue = TriggerQueue((self.pending,))
        unfinished = complete_wild_galawald_trigger(queue, self.resolution)
        self.assertEqual(unfinished[0].status, DecisionStatus.UNKNOWN)
        self.assertEqual(queue.triggers[0].status, TriggerStatus.DECLARED)

        untapped = resolve_wild_galawald_untap(
            self.resolution, self.state, battle_zone_id="battle",
            source_controller_verified=True,
        )
        discarded = resolve_wild_galawald_discard(
            untapped.resolution, untapped.game_state,
            hand_zone_id="p2-hand", graveyard_zone_id="p2-grave",
            selected_card_instance_id="h1",
            effect_instruction_verified=True, zone_identities_verified=True,
            replacement_effects_checked=True, no_replacement_applies=True,
        )
        completed = choose_wild_galawald_optional_draw(
            discarded.resolution, choose_to_draw=False,
        )
        decision, updated_queue = complete_wild_galawald_trigger(queue, completed.resolution)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(updated_queue.triggers[0].status, TriggerStatus.RESOLVED)

    def test_finish_requires_completed_standard_draw_pipeline(self):
        untapped = resolve_wild_galawald_untap(
            self.resolution, self.state, battle_zone_id="battle",
            source_controller_verified=True,
        )
        discarded = resolve_wild_galawald_discard(
            untapped.resolution, untapped.game_state,
            hand_zone_id="p2-hand", graveyard_zone_id="p2-grave",
            selected_card_instance_id="h1",
            effect_instruction_verified=True, zone_identities_verified=True,
            replacement_effects_checked=True, no_replacement_applies=True,
        )
        choice = choose_wild_galawald_optional_draw(discarded.resolution, choose_to_draw=True)
        unfinished = finish_wild_galawald_draw(
            choice.resolution, draw_process=DrawProcess("p1")
        )
        self.assertEqual(unfinished.decision.status, DecisionStatus.UNKNOWN)
        finished = finish_wild_galawald_draw(
            choice.resolution,
            draw_process=DrawProcess("p1", DrawPhase.COMPLETE, False, False, True),
        )
        self.assertEqual(finished.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(finished.resolution.phase, WildGalawaldPhase.COMPLETE)


    def test_replacement_window_integration_commits_unreplaced_discard(self):
        untapped = resolve_wild_galawald_untap(
            self.resolution, self.state, battle_zone_id="battle",
            source_controller_verified=True,
        )
        window = ReplacementWindow(
            "p1", "p2", ReplacementEvent("discard-h1", "h1", "hand-to-graveyard discard")
        )
        result = resolve_wild_galawald_discard_with_replacement_window(
            untapped.resolution, untapped.game_state,
            hand_zone_id="p2-hand", graveyard_zone_id="p2-grave",
            selected_card_instance_id="h1", replacement_window=window,
            effect_instruction_verified=True, zone_identities_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.resolution.phase, WildGalawaldPhase.OPTIONAL_DRAW)
        self.assertTrue(result.resolution.discard_result.actually_discarded)
        self.assertEqual(result.replacement_window.event.status.value, "completed")

    def test_replacement_window_integration_pauses_without_advancing_phase(self):
        untapped = resolve_wild_galawald_untap(
            self.resolution, self.state, battle_zone_id="battle",
            source_controller_verified=True,
        )
        window = ReplacementWindow(
            "p1", "p2", ReplacementEvent("discard-h1", "h1", "hand-to-graveyard discard")
        )
        _, window = window.register_candidate(
            "replace-h1", "p1", "replacement-source",
            applicability_verified=True, applicability_reference="verified official rule",
        )
        result = resolve_wild_galawald_discard_with_replacement_window(
            untapped.resolution, untapped.game_state,
            hand_zone_id="p2-hand", graveyard_zone_id="p2-grave",
            selected_card_instance_id="h1", replacement_window=window,
            effect_instruction_verified=True, zone_identities_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.resolution.phase, WildGalawaldPhase.OPPONENT_DISCARD)
        self.assertIsNone(result.resolution.discard_result)
        self.assertEqual(result.replacement_window, window)
        self.assertEqual(result.game_state.zones[1].cards[0].instance_id, "h1")

    def test_replacement_window_integration_empty_hand_skips_without_window(self):
        untapped = resolve_wild_galawald_untap(
            self.resolution, self.state, battle_zone_id="battle",
            source_controller_verified=True,
        )
        empty_state = GameState(
            self.state.players,
            (untapped.game_state.zones[0], ZoneState("p2-hand", (), "p2", kind=ZoneKind.HAND),
             ZoneState("p2-grave", (), "p2", kind=ZoneKind.GRAVEYARD)),
            "p1",
        )
        result = resolve_wild_galawald_discard_with_replacement_window(
            untapped.resolution, empty_state,
            hand_zone_id="p2-hand", graveyard_zone_id="p2-grave",
            selected_card_instance_id=None, replacement_window=None,
            effect_instruction_verified=True, zone_identities_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.resolution.phase, WildGalawaldPhase.OPTIONAL_DRAW)
        self.assertFalse(result.resolution.discard_result.actually_discarded)


    def test_verified_replacement_resumes_unconditioned_then_draw_without_counting_discard(self):
        untapped = resolve_wild_galawald_untap(
            self.resolution, self.state, battle_zone_id="battle",
            source_controller_verified=True,
        )
        window = ReplacementWindow(
            "p1", "p2", ReplacementEvent("discard-h1", "h1", "hand-to-graveyard discard")
        )
        decision, window = window.register_candidate(
            "replace-h1", "p1", "replacement-source",
            applicability_verified=True, applicability_reference="officially verified replacement",
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        decision, window = window.apply(
            "replace-h1", replacement_outcome_verified=True,
            resulting_event_description="card remains in its owner's hand",
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)

        resumed = resume_wild_galawald_after_replaced_discard(
            untapped.resolution, untapped.game_state,
            replacement_window=window, selected_card_instance_id="h1",
            replacement_resolution_verified=True,
        )
        self.assertEqual(resumed.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(resumed.resolution.phase, WildGalawaldPhase.OPTIONAL_DRAW)
        self.assertFalse(resumed.resolution.discard_result.actually_discarded)
        self.assertIsNone(resumed.resolution.discard_result.discarded_card_instance_id)
        self.assertEqual(resumed.game_state, untapped.game_state)

        draw_choice = choose_wild_galawald_optional_draw(
            resumed.resolution, choose_to_draw=True,
        )
        self.assertEqual(draw_choice.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(draw_choice.resolution.phase, WildGalawaldPhase.DRAW_PROCESS)

    def test_replaced_discard_cannot_resume_without_verified_outcome_or_matching_event(self):
        untapped = resolve_wild_galawald_untap(
            self.resolution, self.state, battle_zone_id="battle",
            source_controller_verified=True,
        )
        window = ReplacementWindow(
            "p1", "p2", ReplacementEvent("discard-h1", "h1", "hand-to-graveyard discard")
        )
        decision, window = window.register_candidate(
            "replace-h1", "p1", "replacement-source",
            applicability_verified=True, applicability_reference="officially verified replacement",
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        decision, window = window.apply(
            "replace-h1", replacement_outcome_verified=True,
            resulting_event_description="card remains in its owner's hand",
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)

        unverified = resume_wild_galawald_after_replaced_discard(
            untapped.resolution, untapped.game_state,
            replacement_window=window, selected_card_instance_id="h1",
            replacement_resolution_verified=False,
        )
        self.assertEqual(unverified.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unverified.resolution.phase, WildGalawaldPhase.OPPONENT_DISCARD)

        wrong_card = resume_wild_galawald_after_replaced_discard(
            untapped.resolution, untapped.game_state,
            replacement_window=window, selected_card_instance_id="h2",
            replacement_resolution_verified=True,
        )
        self.assertEqual(wrong_card.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(wrong_card.resolution.phase, WildGalawaldPhase.OPPONENT_DISCARD)


    def test_verified_replacement_commit_moves_card_then_resumes_optional_draw(self):
        untapped = resolve_wild_galawald_untap(
            self.resolution, self.state, battle_zone_id="battle",
            source_controller_verified=True,
        )
        deck_state = GameState(
            untapped.game_state.players,
            (*untapped.game_state.zones, ZoneState("p2-deck", (), "p2", kind=ZoneKind.DECK)),
            "p1",
        )
        window = ReplacementWindow(
            "p1", "p2", ReplacementEvent("discard-h1", "h1", "hand-to-graveyard discard")
        )
        decision, window = window.register_candidate(
            "replace-h1", "p1", "replacement-source",
            applicability_verified=True, applicability_reference="officially verified replacement",
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        result = apply_wild_galawald_discard_replacement(
            untapped.resolution, deck_state,
            replacement_window=window, replacement_id="replace-h1",
            selected_card_instance_id="h1", hand_zone_id="p2-hand",
            outcome_kind="move",
            resulting_event_description="card moved to its owner's deck instead of being discarded",
            replacement_outcome_verified=True, destination_zone_id="p2-deck",
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.resolution.phase, WildGalawaldPhase.OPTIONAL_DRAW)
        self.assertFalse(result.resolution.discard_result.actually_discarded)
        self.assertEqual(result.replacement_window.event.status.value, "replaced")
        self.assertEqual(result.replacement_window.event.applied_replacement_id, "replace-h1")
        self.assertFalse(next(z for z in result.game_state.zones if z.zone_id == "p2-hand").cards)
        self.assertEqual(next(z for z in result.game_state.zones if z.zone_id == "p2-deck").cards[0].instance_id, "h1")

    def test_failed_verified_replacement_commit_does_not_advance_wild_galawald(self):
        untapped = resolve_wild_galawald_untap(
            self.resolution, self.state, battle_zone_id="battle",
            source_controller_verified=True,
        )
        window = ReplacementWindow(
            "p1", "p2", ReplacementEvent("discard-h1", "h1", "hand-to-graveyard discard")
        )
        _, window = window.register_candidate(
            "replace-h1", "p1", "replacement-source",
            applicability_verified=True, applicability_reference="officially verified replacement",
        )
        result = apply_wild_galawald_discard_replacement(
            untapped.resolution, untapped.game_state,
            replacement_window=window, replacement_id="replace-h1",
            selected_card_instance_id="h1", hand_zone_id="p2-hand",
            outcome_kind="move",
            resulting_event_description="card moved to deck instead of being discarded",
            replacement_outcome_verified=True, destination_zone_id="missing-zone",
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.resolution.phase, WildGalawaldPhase.OPPONENT_DISCARD)
        self.assertEqual(result.game_state, untapped.game_state)
        self.assertEqual(result.replacement_window, window)


if __name__ == "__main__":
    unittest.main()

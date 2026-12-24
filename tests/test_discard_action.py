import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules.discard_action import (
    discard_one_from_own_hand,
    discard_one_from_hand_with_replacement_window,
)
from duelmasters_ai.rules.replacement_effects import ReplacementWindow, ReplacementEvent
from duelmasters_ai.rules.status import DecisionStatus


class DiscardActionTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("p2-hand", (
                    CardInstance("h1", "card-1", "p2"),
                    CardInstance("h2", "card-2", "p2"),
                ), "p2", kind=ZoneKind.HAND),
                ZoneState("p2-grave", (), "p2", kind=ZoneKind.GRAVEYARD),
            ),
            "p1",
        )

    def discard(self, state=None, **overrides):
        args = dict(
            affected_player_id="p2", choosing_player_id="p2",
            hand_zone_id="p2-hand", graveyard_zone_id="p2-grave",
            selected_card_instance_id="h1",
            effect_instruction_verified=True, zone_identities_verified=True,
            replacement_effects_checked=True, no_replacement_applies=True,
        )
        args.update(overrides)
        return discard_one_from_own_hand(state or self.state, **args)

    def replacement_window(self, subject="h1"):
        return ReplacementWindow(
            turn_player_id="p1",
            non_turn_player_id="p2",
            event=ReplacementEvent("discard-h1", subject, "hand-to-graveyard discard"),
        )

    def replacement_aware_discard(self, window=None, **overrides):
        args = dict(
            replacement_window=window or self.replacement_window(),
            affected_player_id="p2", choosing_player_id="p2",
            hand_zone_id="p2-hand", graveyard_zone_id="p2-grave",
            selected_card_instance_id="h1",
            effect_instruction_verified=True, zone_identities_verified=True,
        )
        args.update(overrides)
        return discard_one_from_hand_with_replacement_window(self.state, **args)

    def test_affected_player_selects_and_discards_one_card(self):
        result = self.discard()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertTrue(result.actually_discarded)
        self.assertEqual(result.discarded_card_instance_id, "h1")
        self.assertEqual(tuple(c.instance_id for c in result.game_state.zones[0].cards), ("h2",))
        self.assertEqual(tuple(c.instance_id for c in result.game_state.zones[1].cards), ("h1",))
        self.assertEqual(tuple(c.instance_id for c in self.state.zones[0].cards), ("h1", "h2"))

    def test_someone_else_cannot_choose_the_affected_players_discard(self):
        result = self.discard(choosing_player_id="p1")
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_card_must_be_in_affected_players_hand(self):
        result = self.discard(selected_card_instance_id="missing")
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_unknown_or_applying_replacement_fails_closed(self):
        for flags in (
            {"replacement_effects_checked": False, "no_replacement_applies": True},
            {"replacement_effects_checked": True, "no_replacement_applies": False},
        ):
            with self.subTest(flags=flags):
                result = self.discard(**flags)
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertEqual(result.game_state, self.state)

    def test_empty_hand_skips_discard_and_preserves_state(self):
        empty = GameState(
            self.state.players,
            (ZoneState("p2-hand", (), "p2", kind=ZoneKind.HAND), ZoneState("p2-grave", (), "p2", kind=ZoneKind.GRAVEYARD)),
            "p1",
        )
        result = self.discard(state=empty, selected_card_instance_id=None)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertFalse(result.actually_discarded)
        self.assertEqual(result.game_state, empty)

    def test_empty_hand_rejects_selected_card(self):
        empty = GameState(
            self.state.players,
            (ZoneState("p2-hand", (), "p2", kind=ZoneKind.HAND), ZoneState("p2-grave", (), "p2", kind=ZoneKind.GRAVEYARD)),
            "p1",
        )
        result = self.discard(state=empty, selected_card_instance_id="h1")
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_wrong_zone_kinds_are_rejected(self):
        wrong = GameState(
            self.state.players,
            (
                ZoneState("p2-hand", self.state.zones[0].cards, "p2",
                          kind=ZoneKind.DECK),
                ZoneState("p2-grave", (), "p2", kind=ZoneKind.HAND),
            ),
            "p1",
        )
        result = self.discard(state=wrong)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, wrong)

    def test_invalid_zone_ownership_is_rejected(self):
        bad = GameState(
            self.state.players,
            (self.state.zones[0], ZoneState("p2-grave", (), "p1", kind=ZoneKind.GRAVEYARD)),
            "p1",
        )
        result = self.discard(state=bad)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, bad)

    def test_shared_window_allows_discard_when_no_replacement_is_eligible(self):
        result = self.replacement_aware_discard()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertTrue(result.discard_result.actually_discarded)
        self.assertEqual(result.replacement_window.event.status.value, "completed")
        self.assertEqual(result.discard_result.game_state.zones[1].cards[0].instance_id, "h1")

    def test_shared_window_stops_when_replacement_choice_is_available(self):
        window = self.replacement_window()
        decision, window = window.register_candidate(
            "replace-h1", "p1", "replacement-source",
            applicability_verified=True, applicability_reference="verified rule reference",
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        result = self.replacement_aware_discard(window)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.discard_result)
        self.assertEqual(result.replacement_window, window)
        self.assertEqual(self.state.zones[0].cards[0].instance_id, "h1")

    def test_shared_window_rejects_different_subject_card(self):
        result = self.replacement_aware_discard(self.replacement_window(subject="h2"))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.replacement_window.event.status.value, "open")
        self.assertEqual(self.state.zones[0].cards[0].instance_id, "h1")

    def test_shared_window_rejects_already_resolved_event(self):
        window = self.replacement_window()
        _, window = window.complete_unreplaced_event()
        result = self.replacement_aware_discard(window)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(self.state.zones[0].cards[0].instance_id, "h1")


if __name__ == "__main__":
    unittest.main()

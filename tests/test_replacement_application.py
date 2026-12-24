import unittest

from duelmasters_ai.game.state import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules.replacement_application import apply_verified_zone_replacement
from duelmasters_ai.rules.replacement_effects import ReplacementEvent, ReplacementEventStatus, ReplacementWindow
from duelmasters_ai.rules.status import DecisionStatus


class VerifiedReplacementApplicationTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("hand", (CardInstance("card-1", "def-1", "p1"),), "p1", kind=ZoneKind.HAND),
                ZoneState("graveyard", (), "p1", kind=ZoneKind.GRAVEYARD),
                ZoneState("deck", (), "p1", kind=ZoneKind.DECK),
            ),
            "p1",
        )
        self.window = ReplacementWindow(
            "p1", "p2", ReplacementEvent("event-1", "card-1", "discard card")
        )
        _, self.window = self.window.register_candidate(
            "replacement-1", "p1", "source-1",
            applicability_verified=True,
            applicability_reference="official card text and Ver.1.55 rule 609",
        )

    def apply_it(self, **overrides):
        args = dict(
            replacement_window=self.window,
            replacement_id="replacement-1",
            player_id="p1",
            card_instance_id="card-1",
            source_zone_id="hand",
            outcome_kind="move",
            resulting_event_description="card moved to deck instead of being discarded",
            replacement_outcome_verified=True,
            destination_zone_id="deck",
        )
        args.update(overrides)
        return apply_verified_zone_replacement(self.state, **args)

    def test_verified_alternate_zone_move_and_window_commit_together(self):
        result = self.apply_it()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.replacement_window.event.status, ReplacementEventStatus.REPLACED)
        self.assertEqual(result.replacement_window.event.applied_replacement_id, "replacement-1")
        self.assertEqual(self.state.zones[0].cards[0].instance_id, "card-1")
        self.assertEqual(result.game_state.zones[0].cards, ())
        self.assertEqual(result.game_state.zones[2].cards[0].instance_id, "card-1")

    def test_verified_retention_keeps_card_in_hand_and_marks_event_replaced(self):
        result = self.apply_it(outcome_kind="retain", destination_zone_id=None)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state, self.state)
        self.assertEqual(result.replacement_window.event.status, ReplacementEventStatus.REPLACED)

    def test_mismatched_physical_card_fails_closed(self):
        result = self.apply_it(card_instance_id="different-card")
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)
        self.assertEqual(result.replacement_window, self.window)

    def test_unverified_outcome_fails_closed(self):
        result = self.apply_it(replacement_outcome_verified=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)
        self.assertEqual(result.replacement_window, self.window)

    def test_move_failure_does_not_mark_event_replaced(self):
        result = self.apply_it(destination_zone_id="missing-zone")
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)
        self.assertEqual(result.replacement_window, self.window)

    def test_unsupported_replacement_outcome_fails_closed(self):
        result = self.apply_it(outcome_kind="create-token")
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)
        self.assertEqual(result.replacement_window, self.window)

    def test_replacement_must_be_eligible_under_shared_window(self):
        result = self.apply_it(replacement_id="invented")
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)
        self.assertEqual(result.replacement_window, self.window)


if __name__ == "__main__":
    unittest.main()

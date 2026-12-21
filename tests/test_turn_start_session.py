import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneState, TurnCursor, TurnStep
from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.turn_start import UntapCardFacts
from duelmasters_ai.rules.turn_start_session import (
    TurnStartSession, begin_turn_start, resolve_session_silent_skill,
    collect_session_turn_start_triggers, resolve_session_turn_start_trigger,
)
from duelmasters_ai.rules.turn_start_flow import TurnStartPhase


class TurnStartSessionTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (ZoneState("battle", (
                CardInstance("silent", "d1", "p1", True),
                CardInstance("normal", "d2", "p1", True),
            ), "p1"), ZoneState("opponent", (CardInstance("enemy", "d3", "p2", True),), "p2")),
            "p1",
        )
        self.turn = TurnCursor(1, "p1", TurnStep.TURN_START)
        self.facts = (
            UntapCardFacts("silent", "p1", "battle", True, has_silent_skill=True),
            UntapCardFacts("normal", "p1", "battle", True),
        )
        self.session = TurnStartSession(self.state)

    def begin(self):
        return begin_turn_start(
            self.session, self.turn, turn_player_id="p1", cards=self.facts,
            selected_untap_card_ids=("normal",),
            complete_snapshot_and_effect_checks_verified=True,
        )

    def test_integrates_untap_and_silent_skill_gate(self):
        result = self.begin()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.session.flow.phase, TurnStartPhase.SILENT_SKILL_RESOLUTION)
        self.assertFalse(result.session.game_state.zones[0].cards[1].tapped)
        self.assertTrue(result.session.game_state.zones[0].cards[0].tapped)
        blocked = collect_session_turn_start_triggers(
            result.session, count=0, detection_complete=True, eligibility_verified=True)
        self.assertEqual(blocked.decision.status, DecisionStatus.UNKNOWN)

    def test_silent_skill_requires_confirmed_resolution(self):
        result = self.begin()
        blocked = resolve_session_silent_skill(
            result.session, "silent", effect_resolution_confirmed=False)
        self.assertEqual(blocked.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(blocked.session, result.session)
        done = resolve_session_silent_skill(
            result.session, "silent", effect_resolution_confirmed=True)
        self.assertEqual(done.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(done.session.flow.phase, TurnStartPhase.TURN_START_TRIGGER_COLLECTION)

    def test_all_turn_start_triggers_gate_completion(self):
        session = self.begin().session
        session = resolve_session_silent_skill(
            session, "silent", effect_resolution_confirmed=True).session
        session = collect_session_turn_start_triggers(
            session, count=2, detection_complete=True, eligibility_verified=True).session
        first = resolve_session_turn_start_trigger(session, resolution_confirmed=True)
        self.assertEqual(first.session.flow.phase, TurnStartPhase.TURN_START_TRIGGER_RESOLUTION)
        second = resolve_session_turn_start_trigger(first.session, resolution_confirmed=True)
        self.assertEqual(second.session.flow.phase, TurnStartPhase.COMPLETE)

    def test_failed_begin_does_not_change_session(self):
        bad = begin_turn_start(
            self.session, TurnCursor(1, "p1", TurnStep.DRAW),
            turn_player_id="p1", cards=self.facts,
            selected_untap_card_ids=("normal",),
            complete_snapshot_and_effect_checks_verified=True,
        )
        self.assertEqual(bad.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(bad.session, self.session)


if __name__ == "__main__":
    unittest.main()

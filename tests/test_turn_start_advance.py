import unittest

from duelmasters_ai.game import GameState, PlayerState, ZoneState, TurnCursor, TurnStep
from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.turn_start_flow import TurnStartFlow, TurnStartPhase
from duelmasters_ai.rules.turn_start_session import TurnStartSession
from duelmasters_ai.rules.turn_start_advance import advance_after_turn_start


class TurnStartAdvanceTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState((PlayerState("p1"), PlayerState("p2")), (), "p1")
        self.turn = TurnCursor(1, "p1", TurnStep.TURN_START)

    def test_cannot_advance_before_all_start_triggers_resolve(self):
        session = TurnStartSession(
            self.state,
            TurnStartFlow(TurnStartPhase.TURN_START_TRIGGER_RESOLUTION, (), 1, 0),
        )
        result = advance_after_turn_start(session, self.turn)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.turn, self.turn)

    def test_completed_turn_start_advances_to_draw(self):
        session = TurnStartSession(self.state, TurnStartFlow(TurnStartPhase.COMPLETE))
        result = advance_after_turn_start(session, self.turn)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.turn.step, TurnStep.DRAW)
        self.assertEqual(result.turn.turn_number, 1)

    def test_wrong_cursor_step_is_rejected(self):
        session = TurnStartSession(self.state, TurnStartFlow(TurnStartPhase.COMPLETE))
        result = advance_after_turn_start(session, TurnCursor(1, "p1", TurnStep.MAIN))
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_malformed_session_and_cursor_fail_closed(self):
        for session, turn in ((None, self.turn), (TurnStartSession(self.state), None)):
            result = advance_after_turn_start(session, turn)
            self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
            self.assertIs(result.turn, turn)

    def test_malformed_flow_state_fails_closed(self):
        session = TurnStartSession(
            self.state,
            TurnStartFlow(TurnStartPhase.TURN_START_TRIGGER_RESOLUTION, (), 1, 1),
        )
        result = advance_after_turn_start(session, self.turn)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.turn, self.turn)

    def test_cursor_player_mismatch_fails_closed(self):
        state = GameState((PlayerState("p1"), PlayerState("p2")), (), "p2")
        session = TurnStartSession(state, TurnStartFlow(TurnStartPhase.COMPLETE))
        result = advance_after_turn_start(session, self.turn)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)


if __name__ == "__main__":
    unittest.main()

import unittest

from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.turn_start import TurnStartUntapResult
from duelmasters_ai.rules.status import RuleDecision
from duelmasters_ai.rules.turn_start_flow import TurnStartFlow, TurnStartPhase


class TurnStartFlowTests(unittest.TestCase):
    def legal_untap(self, silent=()):
        return TurnStartUntapResult(
            RuleDecision(DecisionStatus.LEGAL, "ok", "501.1"),
            ("creature-a",),
            tuple(silent),
        )

    def test_silent_skill_must_resolve_before_turn_start_triggers(self):
        flow, result = TurnStartFlow().submit_untap_result(self.legal_untap(("silent-a",)))
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, TurnStartPhase.SILENT_SKILL_RESOLUTION)
        flow, result = flow.collect_turn_start_triggers(count=1, detection_complete=True, eligibility_verified=True)
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertEqual(flow.phase, TurnStartPhase.SILENT_SKILL_RESOLUTION)
        flow, result = flow.resolve_silent_skill("silent-a", effect_resolution_confirmed=True)
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, TurnStartPhase.TURN_START_TRIGGER_COLLECTION)

    def test_unconfirmed_silent_skill_does_not_advance(self):
        flow, _ = TurnStartFlow().submit_untap_result(self.legal_untap(("silent-a",)))
        next_flow, result = flow.resolve_silent_skill("silent-a", effect_resolution_confirmed=False)
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)

    def test_turn_start_triggers_are_collected_only_after_untap(self):
        flow, _ = TurnStartFlow().submit_untap_result(self.legal_untap())
        self.assertEqual(flow.phase, TurnStartPhase.TURN_START_TRIGGER_COLLECTION)
        flow, result = flow.collect_turn_start_triggers(count=2, detection_complete=True, eligibility_verified=True)
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, TurnStartPhase.TURN_START_TRIGGER_RESOLUTION)

    def test_unverified_501_2a_eligibility_stops_flow(self):
        flow, _ = TurnStartFlow().submit_untap_result(self.legal_untap())
        next_flow, result = flow.collect_turn_start_triggers(
            count=0, detection_complete=True, eligibility_verified=False
        )
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)

    def test_incomplete_trigger_detection_stops_flow(self):
        flow, _ = TurnStartFlow().submit_untap_result(self.legal_untap())
        next_flow, result = flow.collect_turn_start_triggers(count=0, detection_complete=False, eligibility_verified=True)
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)

    def test_all_turn_start_triggers_must_resolve(self):
        flow, _ = TurnStartFlow().submit_untap_result(self.legal_untap())
        flow, _ = flow.collect_turn_start_triggers(count=2, detection_complete=True, eligibility_verified=True)
        flow, result = flow.resolve_turn_start_trigger(resolution_confirmed=True)
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, TurnStartPhase.TURN_START_TRIGGER_RESOLUTION)
        flow, result = flow.resolve_turn_start_trigger(resolution_confirmed=True)
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, TurnStartPhase.COMPLETE)

    def test_no_triggers_completes_after_collection(self):
        flow, _ = TurnStartFlow().submit_untap_result(self.legal_untap())
        flow, result = flow.collect_turn_start_triggers(count=0, detection_complete=True, eligibility_verified=True)
        self.assertEqual(result.status, DecisionStatus.LEGAL)
        self.assertEqual(flow.phase, TurnStartPhase.COMPLETE)

    def test_malformed_untap_result_cannot_advance(self):
        flow = TurnStartFlow()
        for malformed in (None, object()):
            next_flow, result = flow.submit_untap_result(malformed)
            self.assertEqual(result.status, DecisionStatus.UNKNOWN)
            self.assertEqual(next_flow, flow)

    def test_duplicate_silent_skill_ids_are_rejected(self):
        malformed = TurnStartUntapResult(
            RuleDecision(DecisionStatus.LEGAL, "ok"),
            ("creature-a",),
            ("silent-a", "silent-a"),
        )
        flow, result = TurnStartFlow().submit_untap_result(malformed)
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertEqual(flow, TurnStartFlow())

    def test_non_boolean_resolution_confirmation_is_rejected(self):
        flow, _ = TurnStartFlow().submit_untap_result(self.legal_untap(("silent-a",)))
        next_flow, result = flow.resolve_silent_skill("silent-a", effect_resolution_confirmed=1)
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)

    def test_non_integer_or_boolean_trigger_count_is_rejected(self):
        flow, _ = TurnStartFlow().submit_untap_result(self.legal_untap())
        for count in (True, "1", -1):
            next_flow, result = flow.collect_turn_start_triggers(
                count=count, detection_complete=True, eligibility_verified=True
            )
            self.assertEqual(result.status, DecisionStatus.UNKNOWN)
            self.assertEqual(next_flow, flow)

    def test_inconsistent_internal_flow_state_is_rejected(self):
        malformed = TurnStartFlow(
            TurnStartPhase.TURN_START_TRIGGER_RESOLUTION, (), 1, 1
        )
        next_flow, result = malformed.resolve_turn_start_trigger(
            resolution_confirmed=True
        )
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, malformed)

    def test_non_boolean_detection_confirmation_is_rejected(self):
        flow, _ = TurnStartFlow().submit_untap_result(self.legal_untap())
        next_flow, result = flow.collect_turn_start_triggers(
            count=0, detection_complete=1, eligibility_verified=True
        )
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertEqual(next_flow, flow)

    def test_invalid_untap_result_cannot_advance(self):
        bad = TurnStartUntapResult(RuleDecision(DecisionStatus.UNKNOWN, "unknown"), (), ())
        flow, result = TurnStartFlow().submit_untap_result(bad)
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)
        self.assertEqual(flow.phase, TurnStartPhase.UNTAP_SELECTION)


if __name__ == "__main__":
    unittest.main()

import unittest

from duelmasters_ai.rules.effect_sequence import (
    EffectResolutionSequence, EffectSequenceStatus,
)
from duelmasters_ai.rules.status import DecisionStatus


class EffectResolutionSequenceTests(unittest.TestCase):
    def test_instructions_must_be_processed_in_order(self):
        seq = EffectResolutionSequence(2)
        decision, updated = seq.complete_instruction(
            1, instruction_checked=True, possible_parts_completed=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(updated, seq)

    def test_unverified_instruction_does_not_advance(self):
        seq = EffectResolutionSequence(1)
        decision, updated = seq.complete_instruction(
            0, instruction_checked=False, possible_parts_completed=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(updated, seq)

    def test_possible_parts_must_be_completed(self):
        seq = EffectResolutionSequence(1)
        decision, updated = seq.complete_instruction(
            0, instruction_checked=True, possible_parts_completed=False)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(updated, seq)

    def test_all_instructions_complete_sequence(self):
        seq = EffectResolutionSequence(2)
        decision, seq = seq.complete_instruction(
            0, instruction_checked=True, possible_parts_completed=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(seq.status, EffectSequenceStatus.RESOLVING)
        decision, seq = seq.complete_instruction(
            1, instruction_checked=True, possible_parts_completed=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertTrue(seq.is_complete)

    def test_trigger_waits_until_current_effect_finishes(self):
        seq = EffectResolutionSequence(1)
        decision, seq = seq.defer_trigger("t1")
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        decision, ids, unchanged = seq.take_deferred_triggers()
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(ids, ())
        self.assertEqual(unchanged, seq)
        _, seq = seq.complete_instruction(
            0, instruction_checked=True, possible_parts_completed=True)
        decision, ids, seq = seq.take_deferred_triggers()
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(ids, ("t1",))
        self.assertEqual(seq.deferred_trigger_ids, ())

    def test_duplicate_trigger_is_rejected(self):
        seq = EffectResolutionSequence(1)
        _, seq = seq.defer_trigger("t1")
        decision, unchanged = seq.defer_trigger("t1")
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, seq)

    def test_completed_sequence_cannot_advance_again(self):
        seq = EffectResolutionSequence(1)
        _, seq = seq.complete_instruction(
            0, instruction_checked=True, possible_parts_completed=True)
        decision, unchanged = seq.complete_instruction(
            0, instruction_checked=True, possible_parts_completed=True)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, seq)


if __name__ == "__main__":
    unittest.main()

import unittest

from duelmasters_ai.rules.tamaseed_creature_entry import (
    record_tamaseed_creature_entry,
)
from duelmasters_ai.rules.status import DecisionStatus


class TamaseedCreatureEntryTests(unittest.TestCase):
    def record(self, *, creature_at_entry=False):
        return record_tamaseed_creature_entry(
            entry_event_id="entry-1",
            card_instance_id="card-1",
            card_type_verified=True,
            is_tamaseed_creature=True,
            creature_status_at_entry=creature_at_entry,
            entry_status_verified=True,
        )

    def test_not_a_creature_at_entry_does_not_count_as_creature_entering(self):
        record, decision = self.record(creature_at_entry=False)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertFalse(record.counts_as_creature_entering)

    def test_creature_at_entry_counts_as_creature_entering(self):
        record, decision = self.record(creature_at_entry=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertTrue(record.counts_as_creature_entering)

    def test_later_becoming_creature_does_not_retroactively_count(self):
        record, _ = self.record(creature_at_entry=False)
        unchanged, decision = record.observe_later_creature_status(
            True, status_verified=True
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(unchanged, record)
        self.assertFalse(unchanged.counts_as_creature_entering)

    def test_later_losing_creature_status_does_not_rewrite_entry(self):
        record, _ = self.record(creature_at_entry=True)
        unchanged, decision = record.observe_later_creature_status(
            False, status_verified=True
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(unchanged, record)
        self.assertTrue(unchanged.counts_as_creature_entering)

    def test_unverified_entry_status_fails_closed(self):
        result = record_tamaseed_creature_entry(
            entry_event_id="entry-1",
            card_instance_id="card-1",
            card_type_verified=True,
            is_tamaseed_creature=True,
            creature_status_at_entry=False,
            entry_status_verified=False,
        )
        self.assertIsNone(result[0])
        self.assertEqual(result[1].status, DecisionStatus.UNKNOWN)

    def test_wrong_card_type_is_not_generalized(self):
        result = record_tamaseed_creature_entry(
            entry_event_id="entry-1",
            card_instance_id="card-1",
            card_type_verified=True,
            is_tamaseed_creature=False,
            creature_status_at_entry=True,
            entry_status_verified=True,
        )
        self.assertIsNone(result[0])
        self.assertEqual(result[1].status, DecisionStatus.UNKNOWN)

    def test_malformed_boolean_fails_closed(self):
        result = record_tamaseed_creature_entry(
            entry_event_id="entry-1",
            card_instance_id="card-1",
            card_type_verified=True,
            is_tamaseed_creature=True,
            creature_status_at_entry="false",
            entry_status_verified=True,
        )
        self.assertIsNone(result[0])
        self.assertEqual(result[1].status, DecisionStatus.UNKNOWN)


if __name__ == "__main__":
    unittest.main()

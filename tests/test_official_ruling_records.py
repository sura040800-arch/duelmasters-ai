import json
import unittest
from pathlib import Path


DATA = Path(__file__).parents[1] / "data" / "official_rulings"


class OfficialRulingRecordTests(unittest.TestCase):
    def test_49913_has_traceable_replacement_ruling(self):
        record = json.loads((DATA / "qa_49913.json").read_text(encoding="utf-8"))
        self.assertEqual(record["status"], "verified")
        self.assertEqual(record["source_url"], "https://dm.takaratomy.co.jp/rule/qa/49913/")
        self.assertIn("101.5b", record["rules_references"])

    def test_all_december_18_indexed_entries_are_registered(self):
        expected = {f"qa_{number}.json" for number in range(49912, 49925)} | {f"qa_{number}.json" for number in range(49925, 49927)} | {f"qa_{number}.json" for number in range(49930, 49932)}
        actual = {path.name for path in DATA.glob("qa_*.json")}
        self.assertTrue(expected.issubset(actual))

    def test_each_indexed_record_has_official_traceability_and_scope(self):
        verified_ids = list(range(49912, 49922))
        for number in verified_ids:
            with self.subTest(qa=number):
                record = json.loads((DATA / f"qa_{number}.json").read_text(encoding="utf-8"))
                self.assertEqual(record["status"], "verified")
                self.assertEqual(record["source_type"], "official_card_qa")
                self.assertEqual(record["published_date"], "2026-12-18")
                self.assertEqual(record["source_url"], f"https://dm.takaratomy.co.jp/rule/qa/{number}/")
                self.assertTrue(record["question"])
                self.assertTrue(record["answer"])
                self.assertTrue(record["cards"])
                self.assertTrue(record["scope"])
                self.assertTrue(record["limitations"])


    def test_related_questions_are_not_used_as_verified_rulings(self):
        for number in [49922, 49923, 49924, 49925, 49926, 49930, 49931]:
            with self.subTest(qa=number):
                record = json.loads((DATA / f"qa_{number}.json").read_text(encoding="utf-8"))
                self.assertEqual(record["status"], "listed_unverified")
                self.assertEqual(record["answer"], "")
                self.assertIn("個別詳細ページ", record["verification_note"])


if __name__ == "__main__":
    unittest.main()

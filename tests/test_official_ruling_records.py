import json
import unittest
from pathlib import Path


class OfficialRulingRecordTests(unittest.TestCase):
    def test_verified_official_qa_record_has_traceable_evidence(self):
        path = Path(__file__).parents[1] / "data" / "official_rulings" / "qa_49913.json"
        record = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(record["status"], "verified")
        self.assertEqual(record["source_type"], "official_card_qa")
        self.assertEqual(record["source_url"], "https://dm.takaratomy.co.jp/rule/qa/49913/")
        self.assertEqual(record["published_date"], "2026-12-18")
        self.assertIn("101.5b", record["rules_references"])
        self.assertTrue(record["question"])
        self.assertTrue(record["answer"])
        self.assertTrue(record["limitations"])


if __name__ == "__main__":
    unittest.main()

import json
import unittest
from pathlib import Path

from duelmasters_ai.rules.official_card_snapshot import official_card_page_url


DATA_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "official_cards"
    / "dimension_card_quaon_gerdo.json"
)


class QuaonGerdoSnapshotSourceLinkageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(DATA_PATH.read_text(encoding="utf-8"))

    def test_every_reviewed_print_id_maps_to_its_exact_canonical_source_url(self):
        records = self.data["physical_card_model"]["printings"]
        self.assertEqual(len(records), 8)
        for record in records:
            with self.subTest(print_id=record["official_print_id"]):
                self.assertEqual(
                    official_card_page_url(record["official_print_id"]),
                    record["official_source_url"],
                )

    def test_no_print_record_can_redirect_its_source_to_another_host(self):
        for record in self.data["physical_card_model"]["printings"]:
            with self.subTest(print_id=record["official_print_id"]):
                self.assertTrue(
                    record["official_source_url"].startswith(
                        "https://dm.takaratomy.co.jp/card/detail/?id="
                    )
                )
                self.assertNotIn("www.", record["official_source_url"])


if __name__ == "__main__":
    unittest.main()

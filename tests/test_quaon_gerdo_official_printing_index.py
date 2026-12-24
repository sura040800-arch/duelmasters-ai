import json
import unittest
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "official_cards" / "dimension_card_quaon_gerdo.json"


class QuaonGerdoOfficialPrintingIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(DATA_PATH.read_text(encoding="utf-8"))

    def test_lists_all_eight_distinct_official_print_records(self):
        records = self.data["physical_card_model"]["printings"]
        ids = [record["official_print_id"] for record in records]
        self.assertEqual(len(records), 8)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), {
            "dm26rp4-SEC001", "dm26rp4-SEC002", "dm26rp4-SEC003", "dm26rp4-SEC004",
            "dm26rp4-SPR002", "dm26rp4-SPR003", "dm26rp4-SPR004", "dm26rp4-SPR005",
        })

    def test_each_physical_print_has_two_faces_not_three(self):
        for record in self.data["physical_card_model"]["printings"]:
            with self.subTest(print_id=record["official_print_id"]):
                self.assertEqual(set(record["physical_faces"]), {"cell", "spell"})
                self.assertEqual(record["physical_faces"]["cell"]["card_type"], "ディメンジョン・セル")
                self.assertEqual(record["physical_faces"]["spell"]["card_type"], "ディメンジョン呪文")

    def test_combined_creature_is_separate_from_physical_faces(self):
        model = self.data["physical_card_model"]
        combined = model["combined_result"]
        self.assertEqual(combined["card_name"], "境界主クゥオーン・ゲルド")
        self.assertEqual(combined["card_type"], "ディメンジョン・スーパー・クリーチャー")
        for record in model["printings"]:
            self.assertNotIn("combined", record["physical_faces"])

    def test_sec_and_spr_print_ids_are_not_collapsed(self):
        records = self.data["physical_card_model"]["printings"]
        by_component = {}
        for record in records:
            by_component.setdefault(record["card_name"], set()).add(record["printing_variant"])
            self.assertEqual(record["official_source_url"],
                "https://dm.takaratomy.co.jp/card/detail/?id=" + record["official_print_id"])
        self.assertEqual(len(by_component), 4)
        self.assertTrue(all(variants == {"SEC", "SPR"} for variants in by_component.values()))

    def test_unprinted_cell_characteristics_are_not_fabricated(self):
        for record in self.data["physical_card_model"]["printings"]:
            cell = record["physical_faces"]["cell"]
            self.assertNotIn("name", cell)
            self.assertNotIn("cost", cell)
            self.assertNotIn("tribes", cell)

    def test_index_does_not_claim_runtime_authority(self):
        boundary = self.data["trust_boundary"]
        self.assertEqual(boundary["runtime_effect"], "none")
        self.assertIn("not a cryptographic signature", boundary["note"])


if __name__ == "__main__":
    unittest.main()

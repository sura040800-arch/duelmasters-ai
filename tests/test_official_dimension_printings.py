import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from duelmasters_ai.rules.official_dimension_printings import (
    OFFICIAL_RULE_PDF,
    OfficialCardRecordError,
    parse_reviewed_dimension_printing_index,
    find_reviewed_dimension_printing,
)


class ReviewedDimensionPrintingAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).parents[1] / "data" / "official_cards" / "dimension_card_quaon_gerdo.json"
        cls.document = json.loads(path.read_text(encoding="utf-8"))

    def test_loads_only_two_face_printing_facts_from_reviewed_record(self):
        records = parse_reviewed_dimension_printing_index(self.document)
        self.assertEqual(len(records), 8)
        self.assertEqual(len({item.official_print_id for item in records}), 8)
        first = records[0]
        self.assertEqual(first.official_print_id, "dm26rp4-SEC001")
        self.assertEqual(first.cell_civilization, "闇")
        self.assertEqual(first.spell_civilization, "光")
        self.assertEqual(first.spell_cost, 5)
        self.assertIn("S・トリガー", first.spell_abilities)
        self.assertEqual(first.official_rules_version, "1.55")
        self.assertTrue(first.source_url.startswith("https://dm.takaratomy.co.jp/card/detail/?id="))

    def test_exact_printing_lookup_uses_checked_in_reviewed_index(self):
        record = find_reviewed_dimension_printing("dm26rp4-SEC003")
        self.assertIsNotNone(record)
        self.assertEqual(record.official_print_id, "dm26rp4-SEC003")
        self.assertEqual(record.whole_card_civilizations, ("闇", "火"))
        self.assertFalse(record.authorization_eligible)

    def test_exact_printing_lookup_fails_closed_for_unknown_or_malformed_id(self):
        self.assertIsNone(find_reviewed_dimension_printing("dm26rp4-SEC999"))
        self.assertIsNone(find_reviewed_dimension_printing("caller-supplied-id"))

    def test_catalog_facts_never_authorize_a_game_action(self):
        records = parse_reviewed_dimension_printing_index(self.document)
        self.assertTrue(all(item.authorization_eligible is False for item in records))

    def test_whole_card_civilizations_follow_official_dimension_faq(self):
        records = parse_reviewed_dimension_printing_index(self.document)
        by_id = {item.official_print_id: item for item in records}
        # FAQ 49932 says a physical Dimension Card has both Cell and Spell
        # civilizations as a card; e.g. the dark/fire printing is multicolor.
        self.assertEqual(
            by_id["dm26rp4-SEC003"].whole_card_civilizations,
            ("闇", "火"),
        )
        self.assertEqual(
            by_id["dm26rp4-SEC001"].whole_card_civilizations,
            ("闇", "光"),
        )
        self.assertTrue(all(item.authorization_eligible is False for item in records))

    def test_rejects_missing_official_rule_source(self):
        changed = copy.deepcopy(self.document)
        changed["official_sources"].remove(OFFICIAL_RULE_PDF)
        with self.assertRaises(OfficialCardRecordError):
            parse_reviewed_dimension_printing_index(changed)

    def test_rejects_missing_official_dimension_faq(self):
        changed = copy.deepcopy(self.document)
        changed["official_sources"].remove("https://dm.takaratomy.co.jp/rule/qa/49932/")
        with self.assertRaises(OfficialCardRecordError):
            parse_reviewed_dimension_printing_index(changed)

    def test_rejects_duplicate_print_identity(self):
        changed = copy.deepcopy(self.document)
        changed["physical_card_model"]["printings"][1]["official_print_id"] = (
            changed["physical_card_model"]["printings"][0]["official_print_id"]
        )
        with self.assertRaises(OfficialCardRecordError):
            parse_reviewed_dimension_printing_index(changed)

    def test_rejects_missing_or_extra_physical_face(self):
        for faces in ({"cell": {"card_type": "ディメンジョン・セル"}},
                      {"cell": {}, "spell": {}, "combined": {}}):
            with self.subTest(faces=faces):
                changed = copy.deepcopy(self.document)
                changed["physical_card_model"]["printings"][0]["physical_faces"] = faces
                with self.assertRaises(OfficialCardRecordError):
                    parse_reviewed_dimension_printing_index(changed)

    def test_rejects_boolean_cost_and_untrusted_card_detail_url(self):
        changed = copy.deepcopy(self.document)
        changed["physical_card_model"]["printings"][0]["physical_faces"]["spell"]["cost"] = True
        with self.assertRaises(OfficialCardRecordError):
            parse_reviewed_dimension_printing_index(changed)

        changed = copy.deepcopy(self.document)
        changed["physical_card_model"]["printings"][0]["official_source_url"] = (
            "https://example.invalid/card"
        )
        with self.assertRaises(OfficialCardRecordError):
            parse_reviewed_dimension_printing_index(changed)

    def test_rejects_noncanonical_or_invalid_review_date(self):
        for checked_date in ("2026/12/24", "2026-13-01", "20261224", ""):
            with self.subTest(checked_date=checked_date):
                changed = copy.deepcopy(self.document)
                changed["checked_date"] = checked_date
                with self.assertRaises(OfficialCardRecordError):
                    parse_reviewed_dimension_printing_index(changed)

    def test_rejects_unknown_rules_version(self):
        changed = copy.deepcopy(self.document)
        changed["official_rules_version"] = "1.54"
        with self.assertRaises(OfficialCardRecordError):
            parse_reviewed_dimension_printing_index(changed)

    def test_exact_lookup_rejects_duplicate_json_keys(self):
        # json.loads normally keeps the last duplicate key. The reviewed index
        # must reject ambiguous provenance instead of silently choosing a value.
        with patch(
            "duelmasters_ai.rules.official_dimension_printings.Path.read_text",
            return_value='{"schema_version":1,"schema_version":1}',
        ):
            with self.assertRaises(OfficialCardRecordError):
                find_reviewed_dimension_printing("dm26rp4-SEC003")


if __name__ == "__main__":
    unittest.main()

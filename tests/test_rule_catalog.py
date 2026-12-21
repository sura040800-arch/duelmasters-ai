import unittest

from duelmasters_ai.rules.catalog import (
    CORE_RULE_REFERENCES,
    OFFICIAL_RULES_UPDATED,
    OFFICIAL_RULES_VERSION,
    Coverage,
    get_rule_reference,
    RuleReference,
    validate_rule_catalog,
)


class OfficialRuleCatalogTests(unittest.TestCase):
    def test_catalog_is_pinned_to_official_version(self):
        self.assertEqual(OFFICIAL_RULES_VERSION, "1.55")
        self.assertEqual(OFFICIAL_RULES_UPDATED, "2026-12-18")

    def test_key_priority_and_replacement_rules_are_referenced(self):
        self.assertIsNotNone(get_rule_reference("101.1"))
        self.assertIsNotNone(get_rule_reference("101.4-101.4g"))
        self.assertIsNotNone(get_rule_reference("101.5-101.5b"))
        self.assertEqual(get_rule_reference("310.1-310.8b").coverage, Coverage.NOT_IMPLEMENTED)
        for section in ("102", "106", "108-118", "109.2a-109.2c", "200-203", "204",
                        "205-208", "300-317", "400-410", "500-512",
                        "600-609", "700-703", "800", "823.1-823.2a"):
            with self.subTest(section=section):
                self.assertIsNotNone(get_rule_reference(section))

    def test_unimplemented_turn_and_effect_systems_are_not_mislabeled(self):
        self.assertEqual(get_rule_reference("500-512").coverage, Coverage.NOT_IMPLEMENTED)
        self.assertEqual(get_rule_reference("600-609").coverage, Coverage.NOT_IMPLEMENTED)
        self.assertEqual(get_rule_reference("823.1-823.2a").coverage, Coverage.NOT_IMPLEMENTED)
        for section in ("801", "802", "803", "804", "805-806", "807-808",
                        "809", "810", "811", "812", "813", "814", "815",
                        "816", "817", "818", "819", "820-821", "822"):
            with self.subTest(section=section):
                self.assertEqual(get_rule_reference(section).coverage, Coverage.NOT_IMPLEMENTED)

    def test_castle_is_not_marked_complete_without_full_execution_integration(self):
        self.assertEqual(get_rule_reference("304").coverage, Coverage.NOT_IMPLEMENTED)

    def test_crossgear_is_not_marked_complete_from_partial_attachment_state(self):
        self.assertEqual(get_rule_reference("303").coverage, Coverage.NOT_IMPLEMENTED)

    def test_composite_card_rules_remain_unimplemented_until_engine_support_exists(self):
        self.assertEqual(
            get_rule_reference("109.2a-109.2c").coverage,
            Coverage.NOT_IMPLEMENTED,
        )

    def test_every_official_card_type_section_is_explicitly_catalogued(self):
        sections = (
            "204.2", "204.3", "300.1", "301", "302", "303", "304",
            "305", "306", "307", "308", "309", "310.1-310.8b",
            "311", "312", "313", "314", "315", "316", "317",
        )
        for section in sections:
            with self.subTest(section=section):
                reference = get_rule_reference(section)
                self.assertIsNotNone(reference)
                self.assertEqual(reference.coverage, Coverage.NOT_IMPLEMENTED)

    def test_official_catalog_metadata_is_structurally_valid(self):
        self.assertEqual(validate_rule_catalog(), ())

    def test_catalog_validator_rejects_malformed_container(self):
        self.assertTrue(validate_rule_catalog([]))

    def test_catalog_validator_rejects_bad_entries_and_duplicate_sections(self):
        entries = (
            RuleReference("101.1", "priority", Coverage.REFERENCE_RECORDED, "official reference"),
            RuleReference("101.1", "duplicate", Coverage.REFERENCE_RECORDED, "duplicate section"),
            object(),
        )
        errors = validate_rule_catalog(entries)
        self.assertTrue(any("section が重複" in error for error in errors))
        self.assertTrue(any("不正です" in error for error in errors))

    def test_catalog_validator_rejects_invalid_metadata_fields(self):
        malformed = RuleReference(" ", "", "implemented", None)
        errors = validate_rule_catalog((malformed,))
        self.assertTrue(any("section が不正" in error for error in errors))
        self.assertTrue(any("topic が不正" in error for error in errors))
        self.assertTrue(any("coverage が不正" in error for error in errors))
        self.assertTrue(any("note が不正" in error for error in errors))

    def test_malformed_section_lookup_fails_closed(self):
        for section in (None, "", "   ", 101, [], {}):
            with self.subTest(section=section):
                self.assertIsNone(get_rule_reference(section))

    def test_all_catalog_entries_have_section_and_topic(self):
        self.assertGreater(len(CORE_RULE_REFERENCES), 0)
        for item in CORE_RULE_REFERENCES:
            self.assertTrue(item.section.strip())
            self.assertTrue(item.topic.strip())


if __name__ == "__main__":
    unittest.main()

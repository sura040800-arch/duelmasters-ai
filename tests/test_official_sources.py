import unittest

from duelmasters_ai.rules.official_sources import (
    OFFICIAL_QA_INDEX_URL,
    OFFICIAL_RULES_VERSION,
    OFFICIAL_RULES_UPDATED,
    OFFICIAL_RULES_PDF_URL,
    OFFICIAL_RULINGS_INDEX_URL,
    RulingEvidenceStatus,
    ruling_may_decide,
)


class OfficialSourceTests(unittest.TestCase):
    def test_official_version_matches_current_published_index(self):
        self.assertEqual(OFFICIAL_RULES_VERSION, "1.55")
        self.assertEqual(OFFICIAL_RULES_UPDATED, "2026-12-18")
        self.assertEqual(
            OFFICIAL_RULES_PDF_URL,
            "https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf",
        )

    def test_official_qa_and_rulings_sources_are_registered(self):
        self.assertIn("/rule/qa/", OFFICIAL_QA_INDEX_URL)
        self.assertIn("/rule/rulechange/change/", OFFICIAL_RULINGS_INDEX_URL)

    def test_unreviewed_ruling_cannot_decide_legality(self):
        self.assertFalse(ruling_may_decide(RulingEvidenceStatus.NOT_RETRIEVED))
        self.assertFalse(ruling_may_decide(RulingEvidenceStatus.RETRIEVED_NEEDS_REVIEW))
        self.assertTrue(ruling_may_decide(RulingEvidenceStatus.VERIFIED))


if __name__ == "__main__":
    unittest.main()

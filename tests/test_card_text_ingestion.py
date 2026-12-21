import unittest

from duelmasters_ai.game.card_definition import AbilityKind, CardFaceDefinition
from duelmasters_ai.rules.card_text_ingestion import (
    TextRecordStatus, ingest_printed_text, promote_verified_ability,
)
from duelmasters_ai.rules.status import DecisionStatus


class PrintedTextIngestionTests(unittest.TestCase):
    def setUp(self):
        self.face = CardFaceDefinition(
            face_id="upper", name="テストカード", card_types=("クリーチャー",),
            printed_text="ブロッカー\n\nこのクリーチャーが出た時、カードを1枚引く。",
        )

    def test_preserves_exact_nonblank_lines_and_original_order(self):
        result = ingest_printed_text(self.face)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual([x.exact_text for x in result.records],
                         ["ブロッカー", "このクリーチャーが出た時、カードを1枚引く。"])
        self.assertEqual([x.paragraph_index for x in result.records], [0, 2])
        self.assertTrue(all(x.status is TextRecordStatus.UNCLASSIFIED for x in result.records))

    def test_does_not_promote_without_official_check(self):
        record = ingest_printed_text(self.face).records[0]
        decision, ability = promote_verified_ability(
            record, official_kind=AbilityKind.STATIC,
            official_source_checked=False, ability_id="a1",
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(ability)

    def test_promotes_only_explicitly_verified_kind(self):
        record = ingest_printed_text(self.face).records[0]
        decision, ability = promote_verified_ability(
            record, official_kind=AbilityKind.STATIC,
            official_source_checked=True, ability_id="a1",
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(ability.printed_text, "ブロッカー")
        self.assertEqual(ability.kind, AbilityKind.STATIC)

    def test_missing_text_is_unknown(self):
        face = CardFaceDefinition("f", "name", ("クリーチャー",))
        result = ingest_printed_text(face)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.records, ())


    def test_non_face_input_returns_unknown_without_raising(self):
        result = ingest_printed_text(None)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.records, ())

    def test_malformed_record_cannot_be_promoted(self):
        record = ingest_printed_text(self.face).records[0]
        malformed = type(record)(None, record.face_id, record.paragraph_index, record.exact_text)
        decision, ability = promote_verified_ability(
            malformed, official_kind=AbilityKind.STATIC,
            official_source_checked=True, ability_id="a1",
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(ability)

    def test_unverified_or_malformed_kind_and_id_fail_closed(self):
        record = ingest_printed_text(self.face).records[0]
        cases = (
            ("static", True, "a1"),
            (AbilityKind.STATIC, True, None),
            (AbilityKind.UNCLASSIFIED, True, "a1"),
            (AbilityKind.STATIC, "yes", "a1"),
        )
        for kind, checked, ability_id in cases:
            with self.subTest(kind=kind, checked=checked, ability_id=ability_id):
                decision, ability = promote_verified_ability(
                    record, official_kind=kind,
                    official_source_checked=checked, ability_id=ability_id,
                )
                self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
                self.assertIsNone(ability)


if __name__ == "__main__":
    unittest.main()

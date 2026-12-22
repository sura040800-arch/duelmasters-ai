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
        expected = {f"qa_{number}.json" for number in range(49912, 49927)} | {f"qa_{number}.json" for number in range(49930, 49934)}
        actual = {path.name for path in DATA.glob("qa_*.json")}
        self.assertTrue(expected.issubset(actual))

    def test_each_indexed_record_has_official_traceability_and_scope(self):
        verified_ids = list(range(49912, 49924)) + [49931, 49932, 49933, 49934, 49935, 49936]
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


    def test_memoatta_related_pages_49924_to_49930_are_individually_verified(self):
        for number in range(49924, 49931):
            with self.subTest(qa=number):
                record = json.loads((DATA / f"qa_{number}.json").read_text(encoding="utf-8"))
                self.assertEqual(record["status"], "verified")
                self.assertTrue(record["answer"])
                self.assertEqual(
                    record["source_url"],
                    f"https://dm.takaratomy.co.jp/rule/qa/{number}/",
                )
                self.assertEqual(record["retrieved_date"], "2026-12-22")
                self.assertIn("公式の個別Q&Aページを直接開き", record["verification_note"])

    def test_dimension_card_official_qa_49932_and_49933_are_verified(self):
        expected = {
            49932: ("ディメンジョン呪文や、ディメンジョン・セルとは何ですか？",
                    "単体では実行できないカードです。"),
            49933: ("《天使と悪魔の墳墓》を唱えた際",
                    "いいえ、できません。"),
        }
        for number, (question_fragment, answer_fragment) in expected.items():
            with self.subTest(qa=number):
                record = json.loads((DATA / f"qa_{number}.json").read_text(encoding="utf-8"))
                self.assertEqual(record["status"], "verified")
                self.assertEqual(record["source_url"], f"https://dm.takaratomy.co.jp/rule/qa/{number}/")
                self.assertEqual(record["published_date"], "2026-12-18")
                self.assertEqual(record["retrieved_date"], "2026-12-22")
                self.assertIn(question_fragment, record["question"])
                self.assertIn(answer_fragment, record["answer"])
                self.assertTrue(record["cards"])
                self.assertTrue(record["scope"])
                self.assertIn("公式Q&Aの登録はゲームエンジンへの実装完了を意味しない", record["verification_note"])

    def test_december_18_official_qa_49934_to_49936_are_verified(self):
        expected = {
            49934: ("攻撃は中止されません。", "クリス＝タブラ＝デウス"),
            49935: ("を出している自分のシールドです。", "深淵天使 ゴルド＝ゴルドラン"),
            49936: ("合計４コスト少なくし、７コストで召喚できます。", "インロー＝ゼッテルロー"),
        }
        for number, (answer_fragment, card_fragment) in expected.items():
            with self.subTest(qa=number):
                record = json.loads((DATA / f"qa_{number}.json").read_text(encoding="utf-8"))
                self.assertEqual(record["status"], "verified")
                self.assertEqual(record["source_type"], "official_card_qa")
                self.assertEqual(record["published_date"], "2026-12-18")
                self.assertEqual(record["retrieved_date"], "2026-12-22")
                self.assertEqual(record["source_url"], f"https://dm.takaratomy.co.jp/rule/qa/{number}/")
                self.assertIn(answer_fragment, record["answer"])
                self.assertIn(card_fragment, " ".join(record["cards"]))
                self.assertTrue(record["scope"])
                self.assertTrue(record["limitations"])
                self.assertIn("公式の個別Q&Aページを直接開き", record["verification_note"])
                self.assertIn("ゲームエンジンへの実装完了を意味しない", record["verification_note"])



    def test_december_18_official_qa_49937_to_49943_are_verified(self):
        expected = {
            49937: ("タマシードとクリーチャー、２つのカードタイプ", "深淵俳聖 コトダマ＝ダーゼン"),
            49938: ("攻撃は中止されます。", "深淵俳聖 コトダマ＝ダーゼン"),
            49939: ("クリーチャーをもう１体出せます。", "キャンベロ"),
            49940: ("指定の種族のうち少なくとも片方", "深淵竜爵 ボルカ＝ボルシャック"),
            49941: ("進化元になれるカードがバトルゾーンになければ", "無限龍王ボルシャック・ライジングNEX"),
            49942: ("アンタップしていても効果を解決します。", "深淵鎧竜 ワイルド＝ガラワルド"),
            49943: ("自分のメインステップ中に", "邪忍 シキガミ＝ゼーシキ"),
        }
        for number, (answer_fragment, card_fragment) in expected.items():
            with self.subTest(qa=number):
                record = json.loads((DATA / f"qa_{number}.json").read_text(encoding="utf-8"))
                self.assertEqual(record["status"], "verified")
                self.assertEqual(record["source_type"], "official_card_qa")
                self.assertEqual(record["published_date"], "2026-12-18")
                self.assertEqual(record["retrieved_date"], "2026-12-22")
                self.assertEqual(record["source_url"], f"https://dm.takaratomy.co.jp/rule/qa/{number}/")
                self.assertIn(answer_fragment, record["answer"])
                self.assertIn(card_fragment, " ".join(record["cards"]))
                self.assertTrue(record["scope"])
                self.assertTrue(record["limitations"])
                self.assertIn("公式の個別Q&Aページを直接開き", record["verification_note"])
                self.assertIn("ゲームエンジンへの実装完了を意味しない", record["verification_note"])

    def test_quaon_gerdo_replacement_card_text_has_official_traceability(self):
        record = json.loads((DATA / "card_quaon_gerdo.json").read_text(encoding="utf-8"))
        self.assertEqual(record["status"], "verified")
        self.assertEqual(record["source_type"], "official_card_text")
        self.assertEqual(
            record["source_url"],
            "https://dm.takaratomy.co.jp/card/detail/?id=dm26rp4-SEC001",
        )
        self.assertIn("dm26rp4-SPR002", record["card_definition_ids"])
        self.assertIn("ゲームに負ける時", record["relevant_text"])
        self.assertIn("４枚", record["relevant_text"])
        self.assertIn("109.2b", record["limitations"][1])
        self.assertIn("未実装", " ".join(record["limitations"]))



if __name__ == "__main__":
    unittest.main()

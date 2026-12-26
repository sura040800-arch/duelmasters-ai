import hashlib
import unittest
from datetime import datetime, timezone

from duelmasters_ai.rules.official_card_snapshot import (
    OfficialCardPageSnapshot,
    OfficialCardSourceError,
    parse_official_card_page,
    verify_quaon_gerdo_printing_snapshot,
    official_card_page_url,
)


def make_snapshot(html, card_id="dm26rp4-SPR002"):
    body = html.encode("utf-8")
    url = official_card_page_url(card_id)
    return OfficialCardPageSnapshot(
        card_id=card_id,
        requested_url=url,
        final_url=url,
        fetched_at=datetime.now(timezone.utc).isoformat(),
        content_type="text/html; charset=utf-8",
        html_bytes=body,
        sha256=hashlib.sha256(body).hexdigest(),
    )


FIXTURE = """
<div class="card-itself">
  <h3>境界主クゥオーン・ゲルド / 久遠の本質の光芒(DM26RP4 SPR2/SPR5)</h3>
  <td class="type">ディメンジョン・セル</td><td class="civil">闇</td>
  <td class="rarelity">SPR</td><td class="cost"></td><td class="power"></td>
  <td class="race"></td><td class="illusttxt">douzen</td>
  <td class="skills full"></td>
</div>
<div class="card-itself">
  <h3>境界主クゥオーン・ゲルド / 久遠の本質の光芒(DM26RP4 SPR2/SPR5)</h3>
  <td class="type">ディメンジョン呪文</td><td class="civil">光</td>
  <td class="rarelity">SPR</td><td class="cost">5</td><td class="power"></td>
  <td class="race"></td>
  <td class="skills full"><li>S・トリガー</li><li>相手のクリーチャーをすべてタップする。</li></td>
</div>
<div class="card-itself">
  <h3>境界主クゥオーン・ゲルド(DM26RP4 SPR2/SPR5)</h3>
  <td class="type">ディメンジョン・スーパー・クリーチャー</td><td class="civil">闇</td>
  <td class="rarelity">SPR</td><td class="cost">666</td><td class="power">666666</td>
  <td class="race">???</td>
  <td class="skills full">
    <li>自分の墓地に《久遠の本質の光芒》、《久遠の本質の湧水》、《久遠の本質の燎火》、《久遠の本質の霊脈》が揃っていれば、合体させ、 [dd01] 支払って《境界主クゥオーン・ゲルド》を召喚してもよい。</li>
    <li>ワールド・ブレイカー</li>
    <li>このクリーチャーは、出たターンに相手プレイヤーを攻撃できる。</li>
    <li>このクリーチャーが攻撃する時、相手は、自身のエレメントを１つと、手札とマナゾーンにある自身のカードを１枚ずつ選び、それらを好きな順序で山札の下に置く。</li>
    <li>このクリーチャーが離れる時または自分がゲームに負ける時、かわりに自分の墓地にあるカードを４枚、シャッフルして山札の下に置いてもよい。</li>
  </td>
</div>
"""


class OfficialDimensionCardHTMLParserTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = make_snapshot(FIXTURE)
        self.printing = {
            "official_print_id": "dm26rp4-SPR002",
            "official_source_url": official_card_page_url("dm26rp4-SPR002"),
            "official_page_catalog_number": "SPR2/SPR5",
            "official_page_rarity_label": "SPR",
            "card_name": "久遠の本質の光芒",
            "illustrator": "douzen",
            "physical_faces": {
                "cell": {"civilization": "闇"},
                "spell": {
                    "civilization": "光",
                    "cost": 5,
                    "abilities": [
                        "S・トリガー",
                        "相手のクリーチャーをすべてタップする。",
                    ],
                },
            },
        }
        self.combined = {
            "card_name": "境界主クゥオーン・ゲルド",
            "civilization": "闇",
            "cost": 666,
            "power": 666666,
            "tribe_display": "???",
            "source_text": "自分の墓地に《久遠の本質の光芒》、《久遠の本質の湧水》、《久遠の本質の燎火》、《久遠の本質の霊脈》が揃っていれば、合体させ、[dd01]支払って《境界主クゥオーン・ゲルド》を召喚してもよい。",
            "abilities": [
                "自分の墓地に《久遠の本質の光芒》、《久遠の本質の湧水》、《久遠の本質の燎火》、《久遠の本質の霊脈》が揃っていれば、合体させ、[dd01]支払って《境界主クゥオーン・ゲルド》を召喚してもよい。",
                "ワールド・ブレイカー",
                "このクリーチャーは、出たターンに相手プレイヤーを攻撃できる。",
                "このクリーチャーが攻撃する時、相手は、自身のエレメントを１つと、手札とマナゾーンにある自身のカードを１枚ずつ選び、それらを好きな順序で山札の下に置く。",
                "このクリーチャーが離れる時または自分がゲームに負ける時、かわりに自分の墓地にあるカードを４枚、シャッフルして山札の下に置いてもよい。",
            ],
        }

    def test_parses_exactly_two_physical_faces_and_separate_combined_result(self):
        sections = parse_official_card_page(self.snapshot)
        self.assertEqual(
            [section.field("type") for section in sections],
            [
                "ディメンジョン・セル",
                "ディメンジョン呪文",
                "ディメンジョン・スーパー・クリーチャー",
            ],
        )

    def test_matches_print_record_and_all_spell_and_combined_text(self):
        self.assertEqual(
            verify_quaon_gerdo_printing_snapshot(
                self.snapshot, self.printing, self.combined
            ),
            (),
        )

    def test_cell_does_not_gain_cost_name_race_or_abilities(self):
        cell = parse_official_card_page(self.snapshot)[0]
        self.assertEqual(cell.field("civil"), "闇")
        for field in ("cost", "power", "race", "skills"):
            self.assertEqual(cell.field(field), "")

    def test_mismatched_print_number_or_text_is_rejected(self):
        changed = dict(self.printing)
        changed["official_page_catalog_number"] = "㊙1/㊙24"
        errors = verify_quaon_gerdo_printing_snapshot(
            self.snapshot, changed, self.combined
        )
        self.assertTrue(any("収録番号" in error for error in errors))

    def test_missing_or_extra_card_blocks_fail_closed(self):
        with self.assertRaises(OfficialCardSourceError):
            parse_official_card_page(make_snapshot(FIXTURE.replace(
                '<div class="card-itself">', '<div class="not-a-card">'
            )))


if __name__ == "__main__":
    unittest.main()

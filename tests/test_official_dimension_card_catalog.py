import hashlib
import unittest
from unittest.mock import patch
from datetime import datetime, timezone

from duelmasters_ai.rules.official_card_snapshot import (
    OfficialCardPageSnapshot, OfficialCardSourceError, official_card_page_url,
)
from duelmasters_ai.rules.official_dimension_card_catalog import (
    build_dimension_card_ingestion, build_reviewed_dimension_card_catalog,
    fetch_runtime_dimension_card_catalog, RuntimeDimensionCardCatalog,
    load_reviewed_dimension_card_index,
)

FIXTURE = """
<div class="card-itself"><h3>境界主クゥオーン・ゲルド / 久遠の本質の光芒(DM26RP4 SPR2/SPR5)</h3>
<td class="type">ディメンジョン・セル</td><td class="civil">闇</td><td class="rarelity">SPR</td>
<td class="cost"></td><td class="power"></td><td class="race"></td><td class="illusttxt">douzen</td><td class="skills full"></td></div>
<div class="card-itself"><h3>境界主クゥオーン・ゲルド / 久遠の本質の光芒(DM26RP4 SPR2/SPR5)</h3>
<td class="type">ディメンジョン呪文</td><td class="civil">光</td><td class="rarelity">SPR</td><td class="cost">5</td><td class="power"></td><td class="race"></td>
<td class="skills full"><li>S・トリガー</li><li>相手のクリーチャーをすべてタップする。</li></td></div>
<div class="card-itself"><h3>境界主クゥオーン・ゲルド(DM26RP4 SPR2/SPR5)</h3>
<td class="type">ディメンジョン・スーパー・クリーチャー</td><td class="civil">闇</td><td class="rarelity">SPR</td><td class="cost">666</td><td class="power">666666</td><td class="race">???</td>
<td class="skills full"><li>自分の墓地に《久遠の本質の光芒》、《久遠の本質の湧水》、《久遠の本質の燎火》、《久遠の本質の霊脈》が揃っていれば、合体させ、 [dd01] 支払って《境界主クゥオーン・ゲルド》を召喚してもよい。</li><li>ワールド・ブレイカー</li><li>このクリーチャーは、出たターンに相手プレイヤーを攻撃できる。</li><li>このクリーチャーが攻撃する時、相手は、自身のエレメントを１つと、手札とマナゾーンにある自身のカードを１枚ずつ選び、それらを好きな順序で山札の下に置く。</li><li>このクリーチャーが離れる時または自分がゲームに負ける時、かわりに自分の墓地にあるカードを４枚、シャッフルして山札の下に置いてもよい。</li></td></div>
"""


class OfficialDimensionCardCatalogTests(unittest.TestCase):
    def setUp(self):
        model = load_reviewed_dimension_card_index()["physical_card_model"]
        self.record = next(row for row in model["printings"] if row["official_print_id"] == "dm26rp4-SPR002")
        self.combined = model["combined_result"]
        body = FIXTURE.encode("utf-8")
        url = official_card_page_url("dm26rp4-SPR002")
        self.snapshot = OfficialCardPageSnapshot(
            card_id="dm26rp4-SPR002", requested_url=url, final_url=url,
            fetched_at=datetime.now(timezone.utc).isoformat(),
            content_type="text/html; charset=utf-8", html_bytes=body,
            sha256=hashlib.sha256(body).hexdigest(),
        )

    def test_builds_two_physical_faces_and_separate_virtual_result(self):
        result = build_dimension_card_ingestion(self.snapshot, self.record, self.combined)
        self.assertEqual(result.validate(), ())
        self.assertEqual(result.physical_card.card_definition_id, "dm26rp4-SPR002")
        self.assertTrue(result.physical_card.is_twin_pact)
        self.assertEqual(len(result.physical_card.faces), 2)
        cell, spell = result.physical_card.faces
        self.assertEqual(cell.card_types, ("ディメンジョン・セル",))
        self.assertEqual(cell.civilizations, ("闇",))
        self.assertIsNone(cell.cost)
        self.assertEqual(cell.tribes, ())
        self.assertEqual(spell.name, "久遠の本質の光芒")
        self.assertEqual(spell.card_types, ("ディメンジョン呪文",))
        self.assertEqual(spell.civilizations, ("光",))
        self.assertEqual(spell.cost, 5)
        self.assertEqual(result.combined_result.card_types, ("ディメンジョン・スーパー・クリーチャー",))
        self.assertEqual(result.combined_result.cost, 666)
        self.assertEqual(result.combined_result.power, 666666)
        self.assertNotIn(result.combined_result, result.physical_card.faces)

    def test_preserves_source_hash_and_separates_face_text(self):
        result = build_dimension_card_ingestion(self.snapshot, self.record, self.combined)
        self.assertEqual(result.source_sha256, self.snapshot.sha256)
        self.assertEqual(result.physical_card.faces[0].printed_text, "")
        self.assertIn("S・トリガー", result.physical_card.faces[1].printed_text)

    def test_rejects_changed_official_source_record(self):
        altered = dict(self.record)
        altered["card_name"] = "別のカード"
        with self.assertRaises(OfficialCardSourceError):
            build_dimension_card_ingestion(self.snapshot, altered, self.combined)

    def test_reviewed_index_has_eight_unique_print_ids(self):
        rows = load_reviewed_dimension_card_index()["physical_card_model"]["printings"]
        ids = [row["official_print_id"] for row in rows]
        self.assertEqual(len(ids), 8)
        self.assertEqual(len(ids), len(set(ids)))


    def test_builds_batch_catalog_without_mixing_virtual_faces(self):
        from duelmasters_ai.rules.official_dimension_card_catalog import (
            build_reviewed_dimension_card_catalog,
        )

        from dataclasses import replace

        item = build_dimension_card_ingestion(self.snapshot, self.record, self.combined)
        ingestions = [item]
        for index in range(1, 8):
            print_id = f"fixture-print-{index}"
            physical = replace(
                item.physical_card,
                card_definition_id=print_id,
                faces=tuple(
                    replace(face, face_id=f"{print_id}:{face.face_id.rsplit(':', 1)[-1]}")
                    for face in item.physical_card.faces
                ),
            )
            combined_face = replace(
                item.combined_result, face_id=f"{print_id}:combined-result"
            )
            ingestions.append(
                replace(item, official_print_id=print_id, physical_card=physical,
                        combined_result=combined_face)
            )

        catalog = build_reviewed_dimension_card_catalog(tuple(ingestions))
        self.assertEqual(catalog.validate(), ())
        self.assertEqual(len(catalog.physical_catalog.definitions), 8)
        self.assertTrue(all(len(item.faces) == 2 for item in catalog.physical_catalog.definitions))
        self.assertEqual(len(catalog.combined_results), 8)
        physical_face_ids = {
            face.face_id
            for definition in catalog.physical_catalog.definitions
            for face in definition.faces
        }
        self.assertTrue(all(face.face_id not in physical_face_ids for face in catalog.combined_results))

    def test_batch_catalog_rejects_duplicate_print_ids(self):
        from duelmasters_ai.rules.official_dimension_card_catalog import (
            build_reviewed_dimension_card_catalog,
        )

        item = build_dimension_card_ingestion(self.snapshot, self.record, self.combined)
        with self.assertRaises(OfficialCardSourceError):
            build_reviewed_dimension_card_catalog((item, item))


if __name__ == "__main__":
    unittest.main()

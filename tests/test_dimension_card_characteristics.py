import unittest

from duelmasters_ai.game.card_definition import CardFaceDefinition
from duelmasters_ai.game.dimension_card_characteristics import (
    project_dimension_card_in_zone,
    project_dimension_card_name,
    project_dimension_combined_face,
    project_dimension_spell_face,
    project_verified_dimension_card_in_zone,
    project_dimension_card_instance_in_zone,
    project_verified_dimension_card_name,
    project_verified_dimension_combined_face,
    project_verified_dimension_spell_face,
)
from duelmasters_ai.rules import official_dimension_card_catalog as official_catalog
from duelmasters_ai.rules.dimension_cards import (
    evaluate_verified_dimension_cell_standalone_execution,
    project_verified_dimension_cell_characteristics,
    evaluate_dimension_cell_instance_standalone_execution,
    project_dimension_cell_instance_characteristics,
)
from duelmasters_ai.rules.status import DecisionStatus
from duelmasters_ai.rules.official_dimension_card_catalog import (
    OfficialDimensionCardIngestion,
    RuntimeDimensionCardCatalog,
)
from duelmasters_ai.game.card_definition import CardCatalog, CardDefinition


PRINT_ID = "dm26rp4-SEC003"


def trusted_test_catalog():
    cell = CardFaceDefinition(
        f"{PRINT_ID}:cell", "（セル面・ゲーム上の名前なし）",
        ("ディメンジョン・セル",), ("闇",),
    )
    spell = CardFaceDefinition(
        f"{PRINT_ID}:spell", "久遠の本質の燎火",
        ("ディメンジョン呪文",), ("火",), cost=4,
    )
    combined = CardFaceDefinition(
        f"{PRINT_ID}:combined-result", "境界主クゥオーン・ゲルド",
        ("ディメンジョン・スーパー・クリーチャー", "クリーチャー"),
        ("闇",), cost=1, power=0,
    )
    physical = CardDefinition(PRINT_ID, (cell, spell), is_twin_pact=True)
    ingestion = OfficialDimensionCardIngestion(
        PRINT_ID, "https://dm.takaratomy.co.jp/card/", "a" * 64,
        physical, combined, (),
    )
    return RuntimeDimensionCardCatalog(
        CardCatalog((physical,)), (combined,), (ingestion,),
        _seal=official_catalog._RUNTIME_CATALOG_SEAL,
    )


class DimensionCardCharacteristicTests(unittest.TestCase):
    def setUp(self):
        self.cell = CardFaceDefinition(
            "synthetic-cell", "display-only-label",
            ("ディメンジョン・セル",), ("闇",),
        )
        self.spell = CardFaceDefinition(
            "synthetic-spell", "久遠の本質の燎火",
            ("ディメンジョン呪文",), ("火",), cost=4,
        )
        self.combined = CardFaceDefinition(
            "synthetic-combined", "境界主クゥオーン・ゲルド",
            ("ディメンジョン・スーパー・クリーチャー", "クリーチャー"),
            ("闇",), cost=666, power=666666,
        )
        self.runtime = trusted_test_catalog()

    def test_legacy_untrusted_face_projection_remains_fail_closed(self):
        self.assertIsNone(project_dimension_card_in_zone(
            "physical-1", "graveyard", spell_face=self.spell, cell_face=self.cell,
        ))
        self.assertIsNone(project_dimension_card_name(
            spell_face=self.spell, cell_face=self.cell,
        ))
        self.assertIsNone(project_dimension_spell_face(
            "physical-1", "stack", spell_face=self.spell,
        ))
        self.assertIsNone(project_dimension_combined_face(
            "combined-1", "battle", combined_face=self.combined,
        ))

    def test_zone_projection_uses_both_official_physical_faces(self):
        result = project_verified_dimension_card_in_zone(
            "physical-1", "graveyard", runtime_catalog=self.runtime,
            official_print_id=PRINT_ID,
        )
        self.assertEqual(result.civilizations, frozenset(("闇", "火")))
        self.assertEqual(result.card_types, frozenset(("ディメンジョン・セル", "ディメンジョン呪文")))

    def test_name_reference_uses_only_spell_face_name(self):
        self.assertEqual(
            project_verified_dimension_card_name(
                runtime_catalog=self.runtime, official_print_id=PRINT_ID,
            ),
            "久遠の本質の燎火",
        )

    def test_spell_face_projection_excludes_cell_characteristics(self):
        result = project_verified_dimension_spell_face(
            "physical-1", "stack", runtime_catalog=self.runtime,
            official_print_id=PRINT_ID,
        )
        self.assertEqual(result.civilizations, frozenset(("火",)))
        self.assertEqual(result.card_types, frozenset(("ディメンジョン呪文",)))

    def test_combined_projection_uses_only_virtual_combined_face(self):
        result = project_verified_dimension_combined_face(
            "combined-1", "battle", runtime_catalog=self.runtime,
            official_print_id=PRINT_ID,
        )
        self.assertEqual(result.civilizations, frozenset(("闇",)))
        self.assertEqual(result.card_types, frozenset(("ディメンジョン・スーパー・クリーチャー", "クリーチャー")))

    def test_fixture_catalog_without_runtime_seal_cannot_project(self):
        untrusted = RuntimeDimensionCardCatalog(
            self.runtime.physical_catalog, self.runtime.combined_results,
            self.runtime.ingestions,
        )
        self.assertIsNone(project_verified_dimension_card_in_zone(
            "physical-1", "graveyard", runtime_catalog=untrusted,
            official_print_id=PRINT_ID,
        ))
        self.assertIsNone(project_verified_dimension_card_name(
            runtime_catalog=untrusted, official_print_id=PRINT_ID,
        ))
        self.assertIsNone(project_verified_dimension_combined_face(
            "combined-1", "battle", runtime_catalog=untrusted,
            official_print_id=PRINT_ID,
        ))


    def test_verified_cell_cannot_be_executed_standalone_under_823_1b(self):
        result = evaluate_verified_dimension_cell_standalone_execution(
            runtime_catalog=self.runtime, official_print_id=PRINT_ID,
        )
        self.assertEqual(result.status, DecisionStatus.ILLEGAL)

    def test_verified_cell_characteristics_follow_823_1b(self):
        decision, characteristics = project_verified_dimension_cell_characteristics(
            runtime_catalog=self.runtime, official_print_id=PRINT_ID,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertIsNone(characteristics.name)
        self.assertEqual(characteristics.cost, 0)
        self.assertEqual(characteristics.tribes, ())

    def test_unsealed_catalog_cannot_authorize_823_1b(self):
        untrusted = RuntimeDimensionCardCatalog(
            self.runtime.physical_catalog, self.runtime.combined_results,
            self.runtime.ingestions,
        )
        decision, characteristics = project_verified_dimension_cell_characteristics(
            runtime_catalog=untrusted, official_print_id=PRINT_ID,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(characteristics)

    def test_unknown_printing_and_malformed_instance_fail_closed(self):
        self.assertIsNone(project_verified_dimension_card_in_zone(
            "physical-1", "graveyard", runtime_catalog=self.runtime,
            official_print_id="unknown-printing",
        ))
        self.assertIsNone(project_verified_dimension_spell_face(
            "", "stack", runtime_catalog=self.runtime, official_print_id=PRINT_ID,
        ))


    def test_game_instance_resolves_exact_printing_from_runtime_catalog(self):
        from duelmasters_ai.game.state import GameState, PlayerState, ZoneKind, ZoneState, CardInstance

        state = GameState(
            players=(PlayerState("p1"),),
            zones=(ZoneState(
                "graveyard",
                cards=(CardInstance("physical-1", PRINT_ID, "p1"),),
                owner_id="p1",
                kind=ZoneKind.GRAVEYARD,
            ),),
            active_player_id="p1",
        )
        result = project_dimension_card_instance_in_zone(
            state, "physical-1", runtime_catalog=self.runtime,
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.instance_id, "physical-1")
        self.assertEqual(result.zone_id, "graveyard")
        self.assertEqual(result.civilizations, frozenset(("闇", "火")))

    def test_game_instance_rejects_wrong_zone_and_unreviewed_printing(self):
        from duelmasters_ai.game.state import GameState, PlayerState, ZoneKind, ZoneState, CardInstance

        state = GameState(
            players=(PlayerState("p1"),),
            zones=(ZoneState(
                "hand",
                cards=(CardInstance("physical-1", PRINT_ID, "p1"),),
                owner_id="p1",
                kind=ZoneKind.HAND,
            ),),
            active_player_id="p1",
        )
        self.assertIsNone(project_dimension_card_instance_in_zone(
            state, "physical-1", runtime_catalog=self.runtime, zone_id="graveyard",
        ))
        unreviewed = GameState(
            players=(PlayerState("p1"),),
            zones=(ZoneState(
                "hand",
                cards=(CardInstance("physical-1", "unreviewed-print", "p1"),),
                owner_id="p1",
                kind=ZoneKind.HAND,
            ),),
            active_player_id="p1",
        )
        self.assertIsNone(project_dimension_card_instance_in_zone(
            unreviewed, "physical-1", runtime_catalog=self.runtime,
        ))

    def test_game_instance_projection_rejects_unsealed_catalog(self):
        from duelmasters_ai.game.state import GameState, PlayerState, ZoneKind, ZoneState, CardInstance

        state = GameState(
            players=(PlayerState("p1"),),
            zones=(ZoneState(
                "graveyard",
                cards=(CardInstance("physical-1", PRINT_ID, "p1"),),
                owner_id="p1",
                kind=ZoneKind.GRAVEYARD,
            ),),
            active_player_id="p1",
        )
        untrusted = RuntimeDimensionCardCatalog(
            self.runtime.physical_catalog, self.runtime.combined_results,
            self.runtime.ingestions,
        )
        self.assertIsNone(project_dimension_card_instance_in_zone(
            state, "physical-1", runtime_catalog=untrusted,
        ))



    def test_live_instance_cell_cannot_be_executed_and_has_zero_cost_characteristics(self):
        from duelmasters_ai.game.state import GameState, PlayerState, ZoneKind, ZoneState, CardInstance

        state = GameState(
            players=(PlayerState("p1"),),
            zones=(ZoneState(
                "hand",
                cards=(CardInstance("physical-cell", PRINT_ID, "p1"),),
                owner_id="p1",
                kind=ZoneKind.HAND,
            ),),
            active_player_id="p1",
        )
        result = evaluate_dimension_cell_instance_standalone_execution(
            state, "physical-cell", runtime_catalog=self.runtime,
        )
        self.assertEqual(result.status, DecisionStatus.ILLEGAL)
        decision, characteristics = project_dimension_cell_instance_characteristics(
            state, "physical-cell", runtime_catalog=self.runtime,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertIsNone(characteristics.name)
        self.assertEqual(characteristics.cost, 0)
        self.assertEqual(characteristics.tribes, ())

    def test_live_instance_cell_rejects_unreviewed_printing(self):
        from duelmasters_ai.game.state import GameState, PlayerState, ZoneKind, ZoneState, CardInstance

        state = GameState(
            players=(PlayerState("p1"),),
            zones=(ZoneState(
                "hand",
                cards=(CardInstance("physical-cell", "unknown-print", "p1"),),
                owner_id="p1",
                kind=ZoneKind.HAND,
            ),),
            active_player_id="p1",
        )
        result = evaluate_dimension_cell_instance_standalone_execution(
            state, "physical-cell", runtime_catalog=self.runtime,
        )
        self.assertEqual(result.status, DecisionStatus.UNKNOWN)


if __name__ == "__main__":
    unittest.main()

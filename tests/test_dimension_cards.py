import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.game.card_definition import (
    AbilityDefinition, AbilityKind, CardCatalog, CardDefinition, CardFaceDefinition,
)
from duelmasters_ai.game.state import CardComposition
from duelmasters_ai.rules.dimension_cards import (
    DimensionAssemblyRecipe, DimensionComponent, validate_dimension_assembly,
    quaon_gerdo_assembly_recipe, validate_quaon_gerdo_assembly,
    register_quaon_gerdo_composition, plan_quaon_gerdo_leave_replacement,
    apply_quaon_gerdo_leave_replacement,
    execute_quaon_gerdo_assembly,
    discover_quaon_gerdo_effective_triggered_abilities,
    QUAON_GERDO_COMBINED_DEFINITION, QUAON_GERDO_COMBINED_FACE,
)
from duelmasters_ai.rules.status import DecisionStatus
from duelmasters_ai.rules.mana_payment import ManaSourceFacts
from duelmasters_ai.rules.card_resolution import move_resolved_card
from duelmasters_ai.rules.dimension_cards import evaluate_dimension_cell_standalone_execution, project_dimension_cell_characteristics


class QuaonGerdoOfficialRecipeTests(unittest.TestCase):
    def setUp(self):
        self.graveyard_id = "p1-graveyard"
        self.card_ids = ("q1", "q2", "q3", "q4")
        recipe = quaon_gerdo_assembly_recipe(self.graveyard_id)
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState(
                    self.graveyard_id,
                    tuple(
                        CardInstance(instance_id, component.card_definition_id, "p1")
                        for instance_id, component in zip(self.card_ids, recipe.components)
                    ),
                    "p1", ZoneKind.GRAVEYARD,
                ),
                ZoneState("p2-graveyard", (), "p2", ZoneKind.GRAVEYARD),
            ),
            "p1",
        )

    def test_recipe_is_exact_four_cards_one_dark_mana(self):
        recipe = quaon_gerdo_assembly_recipe(self.graveyard_id)
        self.assertEqual(
            tuple(component.card_definition_id for component in recipe.components),
            (
                "dm26rp4-SEC001", "dm26rp4-SEC002",
                "dm26rp4-SEC003", "dm26rp4-SEC004",
            ),
        )
        self.assertEqual(recipe.effective_cost, 1)
        self.assertEqual(recipe.required_civilizations, ("闇",))
        self.assertTrue(recipe.official_recipe_verified)

    def test_all_official_spr_alternate_art_ids_are_accepted(self):
        recipe = quaon_gerdo_assembly_recipe(self.graveyard_id)
        alternate_ids = ("dm26rp4-SPR002", "dm26rp4-SPR003",
                         "dm26rp4-SPR004", "dm26rp4-SPR005")
        state = GameState(
            self.state.players,
            (
                ZoneState(
                    self.graveyard_id,
                    tuple(
                        CardInstance(instance_id, card_id, "p1")
                        for instance_id, card_id in zip(self.card_ids, alternate_ids)
                    ),
                    "p1", ZoneKind.GRAVEYARD,
                ),
                self.state.zones[1],
            ),
            "p1",
        )
        result = validate_quaon_gerdo_assembly(
            state, player_id="p1", graveyard_zone_id=self.graveyard_id,
            selected_instance_ids=self.card_ids,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)

    def test_mixed_official_printings_are_accepted(self):
        mixed_ids = ("dm26rp4-SPR002", "dm26rp4-SEC002",
                     "dm26rp4-SPR004", "dm26rp4-SEC004")
        state = GameState(
            self.state.players,
            (
                ZoneState(
                    self.graveyard_id,
                    tuple(
                        CardInstance(instance_id, card_id, "p1")
                        for instance_id, card_id in zip(self.card_ids, mixed_ids)
                    ),
                    "p1", ZoneKind.GRAVEYARD,
                ),
                self.state.zones[1],
            ),
            "p1",
        )
        result = validate_quaon_gerdo_assembly(
            state, player_id="p1", graveyard_zone_id=self.graveyard_id,
            selected_instance_ids=self.card_ids,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)

    def test_duplicate_spell_component_does_not_replace_missing_component(self):
        duplicate_ids = ("dm26rp4-SEC001", "dm26rp4-SPR002",
                         "dm26rp4-SEC003", "dm26rp4-SEC004")
        state = GameState(
            self.state.players,
            (
                ZoneState(
                    self.graveyard_id,
                    tuple(
                        CardInstance(instance_id, card_id, "p1")
                        for instance_id, card_id in zip(self.card_ids, duplicate_ids)
                    ),
                    "p1", ZoneKind.GRAVEYARD,
                ),
                self.state.zones[1],
            ),
            "p1",
        )
        result = validate_quaon_gerdo_assembly(
            state, player_id="p1", graveyard_zone_id=self.graveyard_id,
            selected_instance_ids=self.card_ids,
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_all_four_exact_cards_in_own_graveyard_make_preflight_plan(self):
        result = validate_quaon_gerdo_assembly(
            self.state,
            player_id="p1",
            graveyard_zone_id=self.graveyard_id,
            selected_instance_ids=self.card_ids,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.effective_cost, 1)
        self.assertEqual(result.required_civilizations, ("闇",))
        self.assertEqual(result.combined_card_definition_id, "dm26rp4-quaon-gerdo-combined")
        # This is only a plan; it must not move or combine physical cards.
        self.assertEqual(self.state.revision, 0)
        self.assertEqual(len(self.state.zones[0].cards), 4)


    def test_assembly_rejects_unverified_source_zone_kind(self):
        state = GameState(
            self.state.players,
            (ZoneState(self.graveyard_id, self.state.zones[0].cards, "p1"), self.state.zones[1]),
            "p1",
        )
        result = validate_quaon_gerdo_assembly(
            state, player_id="p1", graveyard_zone_id=self.graveyard_id,
            selected_instance_ids=self.card_ids,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)


    def test_assembly_rejects_zone_without_verified_graveyard_identity(self):
        state = GameState(
            self.state.players,
            (
                ZoneState(self.graveyard_id, self.state.zones[0].cards, "p1"),
                self.state.zones[1],
            ),
            "p1",
        )
        result = validate_quaon_gerdo_assembly(
            state, player_id="p1", graveyard_zone_id=self.graveyard_id,
            selected_instance_ids=self.card_ids,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_assembly_rejects_wrong_zone_kind(self):
        state = GameState(
            self.state.players,
            (
                ZoneState(self.graveyard_id, self.state.zones[0].cards, "p1", ZoneKind.DECK),
                self.state.zones[1],
            ),
            "p1",
        )
        result = validate_quaon_gerdo_assembly(
            state, player_id="p1", graveyard_zone_id=self.graveyard_id,
            selected_instance_ids=self.card_ids,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_missing_or_wrong_component_is_not_a_valid_recipe(self):
        result = validate_quaon_gerdo_assembly(
            self.state,
            player_id="p1",
            graveyard_zone_id=self.graveyard_id,
            selected_instance_ids=("q1", "q2", "q3"),
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_other_players_graveyard_is_rejected(self):
        result = validate_quaon_gerdo_assembly(
            self.state,
            player_id="p1",
            graveyard_zone_id="p2-graveyard",
            selected_instance_ids=self.card_ids,
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_component_owner_does_not_override_its_graveyard_zone(self):
        # Rule 823.2 specifies the player's Graveyard zone, not an additional
        # original-owner restriction on each physical card.
        mixed_owner_state = GameState(
            self.state.players,
            (
                ZoneState(
                    self.graveyard_id,
                    (
                        CardInstance("q1", "dm26rp4-SEC001", "p1"),
                        CardInstance("q2", "dm26rp4-SEC002", "p1"),
                        CardInstance("q3", "dm26rp4-SEC003", "p1"),
                        CardInstance("q4", "dm26rp4-SEC004", "p2"),
                    ),
                    "p1", ZoneKind.GRAVEYARD,
                ),
                self.state.zones[1],
            ),
            "p1",
        )
        result = validate_quaon_gerdo_assembly(
            mixed_owner_state,
            player_id="p1",
            graveyard_zone_id=self.graveyard_id,
            selected_instance_ids=self.card_ids,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)


class DimensionAssemblyValidationTests(unittest.TestCase):
    def test_malformed_recipe_components_fail_closed(self):
        malformed = DimensionAssemblyRecipe(
            recipe_id="bad",
            components=(object(),),
            combined_card_definition_id="combined",
            combined_face_id="face",
            effective_cost=1,
            required_civilizations=("闇",),
            official_recipe_verified=True,
            source_reference="test fixture only",
        )
        state = GameState(
            (PlayerState("p1"),),
            (ZoneState("cell-zone", (CardInstance("a", "cell-a", "p1"),), "p1", ZoneKind.GRAVEYARD),),
            "p1",
        )
        result = validate_dimension_assembly(
            state,
            recipe=malformed,
            selected_instance_ids=("a",),
            zone_requirements_checked=True,
            combined_definition_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.combined_card_definition_id)
        self.assertEqual(state.revision, 0)

    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"),),
            (
                ZoneState("cell-zone", (
                    CardInstance("a", "cell-a", "p1"),
                    CardInstance("b", "cell-b", "p1"),
                ), "p1", ZoneKind.GRAVEYARD),
                ZoneState("other-zone", (CardInstance("c", "cell-c", "p1"),), "p1", ZoneKind.DECK),
            ),
            "p1",
        )
        self.recipe = DimensionAssemblyRecipe(
            recipe_id="official-example-1",
            components=(
                DimensionComponent("cell-a", "cell-zone"),
                DimensionComponent("cell-b", "cell-zone"),
            ),
            combined_card_definition_id="combined-1",
            combined_face_id="combined-face",
            effective_cost=5,
            required_civilizations=("光", "水"),
            official_recipe_verified=True,
            source_reference="公式カード情報・個別Q&Aの確認記録",
        )

    def validate(self, **kwargs):
        args = dict(
            recipe=self.recipe,
            selected_instance_ids=("a", "b"),
            zone_requirements_checked=True,
            combined_definition_checked=True,
        )
        args.update(kwargs)
        return validate_dimension_assembly(self.state, **args)

    def test_marker_only_dimension_cell_face_cannot_prove_official_identity(self):
        cell = CardFaceDefinition(
            "synthetic-cell", "表示用ラベル", ("ディメンジョン・セル",), ("闇",)
        )
        decision = evaluate_dimension_cell_standalone_execution(cell_face=cell)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIn("本人性", decision.reason)

    def test_dimension_cell_projection_fails_closed_without_official_provenance(self):
        cell = CardFaceDefinition(
            "synthetic-cell", "表示用ラベル", ("ディメンジョン・セル",),
            ("闇",), cost=7, tribes=("印刷データの種族欄",)
        )
        decision, projected = project_dimension_cell_characteristics(cell_face=cell)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(projected)
        self.assertEqual(cell.name, "表示用ラベル")
        self.assertEqual(cell.cost, 7)
        self.assertEqual(cell.tribes, ("印刷データの種族欄",))

    def test_unverified_face_does_not_produce_illegal_decision(self):
        non_cell = CardFaceDefinition(
            "spell", "呪文", ("ディメンジョン呪文",), ("光",), cost=5
        )
        decision = evaluate_dimension_cell_standalone_execution(cell_face=non_cell)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)


    def test_general_assembly_rejects_unknown_source_zone_kind(self):
        state = GameState(
            self.state.players,
            (
                ZoneState("cell-zone", self.state.zones[0].cards, "p1"),
                self.state.zones[1],
            ),
            "p1",
        )
        result = validate_dimension_assembly(
            state, recipe=self.recipe, selected_instance_ids=("a", "b"),
            zone_requirements_checked=True, combined_definition_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_verified_recipe_and_matching_cards_produce_plan_only(self):
        result = self.validate()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.component_instance_ids, ("a", "b"))
        self.assertEqual(result.combined_card_definition_id, "combined-1")
        self.assertEqual(result.effective_cost, 5)
        # Planning must not mutate or replace physical cards.
        self.assertEqual(self.state.zones[0].cards[0].instance_id, "a")
        self.assertEqual(self.state.revision, 0)

    def test_unverified_recipe_is_unknown(self):
        recipe = DimensionAssemblyRecipe(
            **{**self.recipe.__dict__, "official_recipe_verified": False}
        )
        result = self.validate(recipe=recipe)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.combined_card_definition_id)

    def test_unchecked_zone_or_combined_definition_is_unknown(self):
        self.assertEqual(
            self.validate(zone_requirements_checked=False).decision.status,
            DecisionStatus.UNKNOWN,
        )
        self.assertEqual(
            self.validate(combined_definition_checked=False).decision.status,
            DecisionStatus.UNKNOWN,
        )

    def test_wrong_component_or_zone_is_rejected(self):
        self.assertEqual(
            self.validate(selected_instance_ids=("a", "c")).decision.status,
            DecisionStatus.ILLEGAL,
        )

    def test_wrong_component_count_is_rejected(self):
        self.assertEqual(
            self.validate(selected_instance_ids=("a",)).decision.status,
            DecisionStatus.ILLEGAL,
        )

    def test_duplicate_physical_instance_is_unknown(self):
        self.assertEqual(
            self.validate(selected_instance_ids=("a", "a")).decision.status,
            DecisionStatus.UNKNOWN,
        )

    def test_missing_physical_instance_is_rejected(self):
        self.assertEqual(
            self.validate(selected_instance_ids=("a", "missing")).decision.status,
            DecisionStatus.ILLEGAL,
        )

    def test_malformed_selected_ids_fail_closed_without_exception(self):
        for selected in ("a,b", ("a", None), (" ", "b")):
            with self.subTest(selected=selected):
                result = self.validate(selected_instance_ids=selected)
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertIsNone(result.combined_card_definition_id)

    def test_malformed_recipe_fields_fail_closed_without_exception(self):
        malformed = DimensionAssemblyRecipe(
            recipe_id=None,
            components=(DimensionComponent("cell-a", "cell-zone"),),
            combined_card_definition_id="combined-1",
            combined_face_id="combined-face",
            effective_cost=5,
            required_civilizations=("光",),
            official_recipe_verified=True,
            source_reference="official",
        )
        result = self.validate(recipe=malformed)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.combined_card_definition_id)

    def test_non_recipe_input_fails_closed_without_exception(self):
        result = self.validate(recipe=None)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.combined_card_definition_id)


    def test_malformed_preflight_confirmation_flags_fail_closed(self):
        for field, value in (
            ("zone_requirements_checked", 1),
            ("combined_definition_checked", "yes"),
        ):
            with self.subTest(field=field):
                result = self.validate(**{field: value})
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertIsNone(result.combined_card_definition_id)





class QuaonGerdoAtomicSummonTests(unittest.TestCase):
    def setUp(self):
        self.component_ids = ("q1", "q2", "q3", "q4")
        recipe = quaon_gerdo_assembly_recipe("graveyard")
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState(
                    "graveyard",
                    tuple(
                        CardInstance(instance_id, component.card_definition_id, "p1")
                        for instance_id, component in zip(self.component_ids, recipe.components)
                    ),
                    "p1", ZoneKind.GRAVEYARD,
                ),
                ZoneState(
                    "mana",
                    (CardInstance("dark-mana", "dark-mana-def", "p1"),),
                    "p1", ZoneKind.MANA,
                ),
                ZoneState("battle", (), None, ZoneKind.BATTLE),
            ),
            "p1",
        )
        self.args = dict(
            player_id="p1",
            composition_id="quaon-live-1",
            graveyard_zone_id="graveyard",
            mana_zone_id="mana",
            battle_zone_id="battle",
            selected_component_instance_ids=self.component_ids,
            mana_sources=(ManaSourceFacts("dark-mana", ("闇",), False),),
            selected_mana_card_ids=("dark-mana",),
            assigned_civilizations=(("dark-mana", "闇"),),
            effective_cost=1,
            cost_modifiers_checked=True,
            payment_effects_checked=True,
            summon_legality_checked=True,
            summon_permitted=True,
            replacement_effects_checked=True,
            no_replacement_applies=True,
            combined_face_checked=True,
            controller_verified=True,
            enters_tapped_checked=True,
            enters_tapped=False,
        )

    def test_atomic_payment_and_four_card_entry(self):
        result = execute_quaon_gerdo_assembly(self.state, **self.args)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.paid_mana_card_ids, ("dark-mana",))
        self.assertEqual(result.entered_card_instance_ids, self.component_ids)
        zones = {zone.zone_id: zone for zone in result.game_state.zones}
        self.assertEqual(zones["graveyard"].cards, ())
        self.assertEqual(
            tuple(card.instance_id for card in zones["battle"].cards),
            self.component_ids,
        )
        self.assertTrue(zones["mana"].cards[0].tapped)
        self.assertEqual(len(result.game_state.compositions), 1)
        composition = result.game_state.compositions[0]
        self.assertEqual(composition.structure_kind, "dimension_super_creature")
        self.assertEqual(composition.component_instance_ids, self.component_ids)
        self.assertEqual(composition.effective_face_id, "combined")
        self.assertEqual(result.game_state.revision, self.state.revision + 2)
        self.assertEqual(len(self.state.zones[0].cards), 4)

    def test_successful_summon_emits_single_verified_entry_event_for_combined_element(self):
        result = execute_quaon_gerdo_assembly(self.state, **self.args)
        event = result.battle_zone_entry_event
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertIsNotNone(event)
        self.assertTrue(event.movement_verified)
        self.assertEqual(event.battle_zone_id, "battle")
        self.assertEqual(event.entered_card_instance_ids, self.component_ids)
        self.assertEqual(event.event_id, f"dimension-entry:quaon-live-1:{result.game_state.revision}")

    def test_selected_component_order_is_preserved_in_battle_zone_and_composition(self):
        selected = tuple(reversed(self.component_ids))
        result = execute_quaon_gerdo_assembly(
            self.state,
            **dict(self.args, selected_component_instance_ids=selected),
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        zones = {zone.zone_id: zone for zone in result.game_state.zones}
        self.assertEqual(
            tuple(card.instance_id for card in zones["battle"].cards),
            selected,
        )
        self.assertEqual(
            result.game_state.compositions[0].component_instance_ids,
            selected,
        )

    def test_insufficient_mana_rolls_back_everything(self):
        args = dict(self.args)
        args["mana_sources"] = (ManaSourceFacts("dark-mana", ("闇",), True),)
        tapped_state = GameState(
            self.state.players,
            (
                self.state.zones[0],
                ZoneState(
                    "mana",
                    (CardInstance("dark-mana", "dark-mana-def", "p1", True),),
                    "p1", ZoneKind.MANA,
                ),
                self.state.zones[2],
            ),
            "p1",
        )
        result = execute_quaon_gerdo_assembly(tapped_state, **args)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, tapped_state)

    def test_unresolved_replacement_window_prevents_payment_and_entry(self):
        result = execute_quaon_gerdo_assembly(
            self.state, **dict(self.args, no_replacement_applies=False)
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_unverified_summon_legality_prevents_payment_and_entry(self):
        result = execute_quaon_gerdo_assembly(
            self.state, **dict(self.args, summon_legality_checked=False)
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_malformed_mana_facts_fail_closed_without_exception(self):
        args = dict(self.args)
        args["mana_sources"] = (ManaSourceFacts("dark-mana", ("闇",), "untapped"),)
        result = execute_quaon_gerdo_assembly(self.state, **args)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_malformed_selected_mana_ids_fail_closed_without_exception(self):
        result = execute_quaon_gerdo_assembly(
            self.state, **dict(self.args, selected_mana_card_ids=("dark-mana", None))
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_wrong_battle_zone_kind_prevents_payment_and_entry(self):
        wrong_state = GameState(
            self.state.players,
            (
                self.state.zones[0],
                self.state.zones[1],
                ZoneState("battle", (), None, ZoneKind.DECK),
            ),
            "p1",
        )
        result = execute_quaon_gerdo_assembly(wrong_state, **self.args)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, wrong_state)


class QuaonGerdoCompositionAndReplacementTests(unittest.TestCase):
    def setUp(self):
        self.component_ids = ("q1", "q2", "q3", "q4")
        self.definitions = (
            "dm26rp4-SEC001", "dm26rp4-SEC002",
            "dm26rp4-SEC003", "dm26rp4-SEC004",
        )
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState(
                    "battle",
                    tuple(
                        CardInstance(iid, definition, "p1")
                        for iid, definition in zip(self.component_ids, self.definitions)
                    ),
                    None, ZoneKind.BATTLE,
                ),
                ZoneState(
                    "p1-graveyard",
                    tuple(CardInstance("g" + str(i), "grave-" + str(i), "p1")
                          for i in range(4)),
                    "p1", ZoneKind.GRAVEYARD,
                ),
                ZoneState("p1-deck", (), "p1", ZoneKind.DECK),
                ZoneState("p2-graveyard", (), "p2", ZoneKind.GRAVEYARD),
            ),
            "p1",
        )

    def register(self, **overrides):
        args = dict(
            player_id="p1",
            composition_id="quon-1",
            battle_zone_id="battle",
            component_instance_ids=self.component_ids,
            summon_completed=True,
            combined_face_checked=True,
            controller_verified=True,
            battle_zone_identity_checked=True,
        )
        args.update(overrides)
        return register_quaon_gerdo_composition(self.state, **args)

    def test_registers_four_physical_cards_as_one_composition_after_summon(self):
        result = self.register()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(len(result.game_state.compositions), 1)
        composition = result.game_state.compositions[0]
        self.assertEqual(composition.structure_kind, "dimension_super_creature")
        self.assertEqual(composition.component_instance_ids, self.component_ids)
        self.assertEqual(composition.effective_face_id, "combined")
        self.assertEqual(composition.controller_id, "p1")
        self.assertEqual(result.game_state.revision, 1)
        self.assertEqual(self.state.compositions, ())

    def test_composition_registration_requires_completed_summon(self):
        result = self.register(summon_completed=False)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_composition_registration_requires_verified_combined_face(self):
        result = self.register(combined_face_checked=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_composition_registration_requires_verified_controller(self):
        result = self.register(controller_verified=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_composition_registration_requires_verified_battle_zone(self):
        result = self.register(battle_zone_identity_checked=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)


    def test_composition_registration_checks_actual_battle_zone_kind(self):
        wrong_zone_state = GameState(
            self.state.players,
            (
                ZoneState("battle", self.state.zones[0].cards, None, ZoneKind.DECK),
                *self.state.zones[1:],
            ),
            "p1",
        )
        result = register_quaon_gerdo_composition(
            wrong_zone_state, player_id="p1", composition_id="quon-1",
            battle_zone_id="battle", component_instance_ids=self.component_ids,
            summon_completed=True, combined_face_checked=True,
            controller_verified=True, battle_zone_identity_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, wrong_zone_state)

    def test_wrong_component_or_zone_cannot_be_registered(self):
        result = self.register(component_instance_ids=("q1", "q2", "q3", "missing"))
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_single_component_move_after_composition_registration_fails_closed(self):
        registered = self.register()
        result = move_resolved_card(
            registered.game_state,
            player_id="p1",
            card_instance_id="q1",
            source_zone_id="battle",
            destination_zone_id="p1-graveyard",
            resolution_complete=True,
            destination_rule_checked=True,
            movement_authorization_checked=True,
            movement_authorized=True,
            destination_tapped=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, registered.game_state)

    def test_leave_replacement_is_only_preflighted_not_applied(self):
        registered = self.register()
        result = plan_quaon_gerdo_leave_replacement(
            registered.game_state,
            player_id="p1",
            composition_id="quon-1",
            battle_zone_id="battle",
            event_kind="leave_battle_zone",
            whole_element_departure_verified=True,
            graveyard_zone_id="p1-graveyard",
            deck_zone_id="p1-deck",
            selected_graveyard_instance_ids=("g0", "g1", "g2", "g3"),
            leave_or_loss_event_confirmed=True,
            printed_replacement_ability_checked=True,
            battle_zone_identity_checked=True,
            graveyard_zone_identity_checked=True,
            deck_zone_identity_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.graveyard_card_instance_ids, ("g0", "g1", "g2", "g3"))
        self.assertEqual(result.deck_zone_id, "p1-deck")
        self.assertEqual(registered.game_state.revision, 1)
        self.assertEqual(len(registered.game_state.zones[1].cards), 4)
        self.assertEqual(registered.game_state.zones[2].cards, ())

    def test_single_component_departure_is_not_treated_as_creature_departure(self):
        registered = self.register()
        result = plan_quaon_gerdo_leave_replacement(
            registered.game_state,
            player_id="p1",
            composition_id="quon-1",
            battle_zone_id="battle",
            event_kind="leave_battle_zone",
            graveyard_zone_id="p1-graveyard",
            deck_zone_id="p1-deck",
            selected_graveyard_instance_ids=("g0", "g1", "g2", "g3"),
            leave_or_loss_event_confirmed=True,
            printed_replacement_ability_checked=True,
            battle_zone_identity_checked=True,
            graveyard_zone_identity_checked=True,
            deck_zone_identity_checked=True,
            whole_element_departure_verified=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(registered.game_state.revision, 1)

    def test_leave_replacement_applies_shuffle_bottom_and_cancels_event(self):
        registered = self.register()
        plan = plan_quaon_gerdo_leave_replacement(
            registered.game_state,
            player_id="p1",
            composition_id="quon-1",
            battle_zone_id="battle",
            event_kind="leave_battle_zone",
            whole_element_departure_verified=True,
            graveyard_zone_id="p1-graveyard",
            deck_zone_id="p1-deck",
            selected_graveyard_instance_ids=("g0", "g1", "g2", "g3"),
            leave_or_loss_event_confirmed=True,
            printed_replacement_ability_checked=True,
            battle_zone_identity_checked=True,
            graveyard_zone_identity_checked=True,
            deck_zone_identity_checked=True,
        )
        result = apply_quaon_gerdo_leave_replacement(
            registered.game_state, plan=plan,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertTrue(result.event_replaced)
        self.assertEqual(set(result.shuffled_card_instance_ids), {"g0", "g1", "g2", "g3"})
        self.assertEqual(
            tuple(card.instance_id for card in result.game_state.zones[2].cards[-4:]),
            result.shuffled_card_instance_ids,
        )
        self.assertEqual(result.game_state.zones[1].cards, ())
        self.assertEqual(result.game_state.zones[0].cards, registered.game_state.zones[0].cards)
        self.assertEqual(result.game_state.compositions, registered.game_state.compositions)
        self.assertEqual(result.game_state.revision, registered.game_state.revision + 1)

    def test_leave_replacement_rejects_stale_plan_without_mutation(self):
        registered = self.register()
        plan = plan_quaon_gerdo_leave_replacement(
            registered.game_state,
            player_id="p1",
            composition_id="quon-1",
            battle_zone_id="battle",
            event_kind="player_loses_game",
            graveyard_zone_id="p1-graveyard",
            deck_zone_id="p1-deck",
            selected_graveyard_instance_ids=("g0", "g1", "g2", "g3"),
            leave_or_loss_event_confirmed=True,
            printed_replacement_ability_checked=True,
            battle_zone_identity_checked=True,
            graveyard_zone_identity_checked=True,
            deck_zone_identity_checked=True,
        )
        changed = GameState(
            registered.game_state.players,
            registered.game_state.zones,
            registered.game_state.active_player_id,
            revision=registered.game_state.revision + 1,
            compositions=registered.game_state.compositions,
        )
        result = apply_quaon_gerdo_leave_replacement(changed, plan=plan)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, changed)
        self.assertFalse(result.event_replaced)

    def test_leave_replacement_requires_four_distinct_cards_in_own_graveyard(self):
        registered = self.register()
        result = plan_quaon_gerdo_leave_replacement(
            registered.game_state,
            player_id="p1",
            composition_id="quon-1",
            battle_zone_id="battle",
            event_kind="player_loses_game",
            graveyard_zone_id="p1-graveyard",
            deck_zone_id="p1-deck",
            selected_graveyard_instance_ids=("g0", "g1", "g2"),
            leave_or_loss_event_confirmed=True,
            printed_replacement_ability_checked=True,
            battle_zone_identity_checked=True,
            graveyard_zone_identity_checked=True,
            deck_zone_identity_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_leave_replacement_requires_verified_zone_identities(self):
        registered = self.register()
        result = plan_quaon_gerdo_leave_replacement(
            registered.game_state,
            player_id="p1",
            composition_id="quon-1",
            battle_zone_id="battle",
            event_kind="leave_battle_zone",
            whole_element_departure_verified=True,
            graveyard_zone_id="p1-graveyard",
            deck_zone_id="p1-deck",
            selected_graveyard_instance_ids=("g0", "g1", "g2", "g3"),
            leave_or_loss_event_confirmed=True,
            printed_replacement_ability_checked=True,
            battle_zone_identity_checked=True,
            graveyard_zone_identity_checked=True,
            deck_zone_identity_checked=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_leave_replacement_rejects_non_controller(self):
        registered = self.register()
        result = plan_quaon_gerdo_leave_replacement(
            registered.game_state,
            player_id="p2",
            composition_id="quon-1",
            battle_zone_id="battle",
            event_kind="leave_battle_zone",
            whole_element_departure_verified=True,
            graveyard_zone_id="p2-graveyard",
            deck_zone_id="p1-deck",
            selected_graveyard_instance_ids=("g0", "g1", "g2", "g3"),
            leave_or_loss_event_confirmed=True,
            printed_replacement_ability_checked=True,
            battle_zone_identity_checked=True,
            graveyard_zone_identity_checked=True,
            deck_zone_identity_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_unverified_leave_event_fails_closed(self):
        registered = self.register()
        result = plan_quaon_gerdo_leave_replacement(
            registered.game_state,
            player_id="p1",
            composition_id="quon-1",
            battle_zone_id="battle",
            event_kind="leave_battle_zone",
            whole_element_departure_verified=True,
            graveyard_zone_id="p1-graveyard",
            deck_zone_id="p1-deck",
            selected_graveyard_instance_ids=("g0", "g1", "g2", "g3"),
            leave_or_loss_event_confirmed=False,
            printed_replacement_ability_checked=True,
            battle_zone_identity_checked=True,
            graveyard_zone_identity_checked=True,
            deck_zone_identity_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)


    def test_registration_rejects_non_boolean_confirmation_flags(self):
        for field in (
            "summon_completed", "combined_face_checked",
            "controller_verified", "battle_zone_identity_checked",
        ):
            with self.subTest(field=field):
                result = self.register(**{field: 1})
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertEqual(result.game_state, self.state)

    def test_registration_rejects_missing_or_wrong_game_state_without_exception(self):
        result = register_quaon_gerdo_composition(
            None,
            player_id="p1", composition_id="quon-1", battle_zone_id="battle",
            component_instance_ids=self.component_ids, summon_completed=True,
            combined_face_checked=True, controller_verified=True,
            battle_zone_identity_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.game_state)

    def test_replacement_rejects_non_boolean_confirmation_flags(self):
        registered = self.register()
        base = dict(
            player_id="p1", composition_id="quon-1", battle_zone_id="battle",
            event_kind="leave_battle_zone", whole_element_departure_verified=True, graveyard_zone_id="p1-graveyard",
            deck_zone_id="p1-deck",
            selected_graveyard_instance_ids=("g0", "g1", "g2", "g3"),
            leave_or_loss_event_confirmed=True,
            printed_replacement_ability_checked=True,
            battle_zone_identity_checked=True,
            graveyard_zone_identity_checked=True,
            deck_zone_identity_checked=True,
        )
        for field in (
            "leave_or_loss_event_confirmed", "printed_replacement_ability_checked",
            "battle_zone_identity_checked", "graveyard_zone_identity_checked",
            "deck_zone_identity_checked",
        ):
            with self.subTest(field=field):
                args = dict(base)
                args[field] = 1
                result = plan_quaon_gerdo_leave_replacement(registered.game_state, **args)
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_replacement_rejects_non_string_event_kind_without_exception(self):
        registered = self.register()
        args = dict(
            player_id="p1", composition_id="quon-1", battle_zone_id="battle",
            event_kind=None, graveyard_zone_id="p1-graveyard", deck_zone_id="p1-deck",
            selected_graveyard_instance_ids=("g0", "g1", "g2", "g3"),
            leave_or_loss_event_confirmed=True,
            printed_replacement_ability_checked=True,
            battle_zone_identity_checked=True,
            graveyard_zone_identity_checked=True,
            deck_zone_identity_checked=True,
        )
        result = plan_quaon_gerdo_leave_replacement(registered.game_state, **args)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_replacement_rejects_missing_or_wrong_game_state_without_exception(self):
        args = dict(
            player_id="p1", composition_id="quon-1", battle_zone_id="battle",
            event_kind="leave_battle_zone", whole_element_departure_verified=True, graveyard_zone_id="p1-graveyard",
            deck_zone_id="p1-deck",
            selected_graveyard_instance_ids=("g0", "g1", "g2", "g3"),
            leave_or_loss_event_confirmed=True,
            printed_replacement_ability_checked=True,
            battle_zone_identity_checked=True,
            graveyard_zone_identity_checked=True,
            deck_zone_identity_checked=True,
        )
        result = plan_quaon_gerdo_leave_replacement(None, **args)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_assembly_preflight_rejects_missing_game_state_without_exception(self):
        result = validate_quaon_gerdo_assembly(
            None, player_id="p1", graveyard_zone_id="p1-graveyard",
            selected_instance_ids=self.component_ids,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)



class QuaonGerdoEffectiveAbilityDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.component_ids = ("q1", "q2", "q3", "q4")
        definitions = (
            "dm26rp4-SEC001", "dm26rp4-SEC002",
            "dm26rp4-SEC003", "dm26rp4-SEC004",
        )
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState(
                    "battle",
                    tuple(CardInstance(iid, definition, "p1")
                          for iid, definition in zip(self.component_ids, definitions)),
                    None, ZoneKind.BATTLE,
                ),
            ),
            "p1",
            compositions=(
                CardComposition(
                    "quaon-1", "dimension_super_creature", self.component_ids,
                    effective_face_id=QUAON_GERDO_COMBINED_FACE,
                    controller_id="p1",
                ),
            ),
        )
        self.combined_face = CardFaceDefinition(
            QUAON_GERDO_COMBINED_FACE, "境界主クゥオーン・ゲルド",
            ("クリーチャー",), ("闇",), 1, 99999,
            printed_text="攻撃する時、能力テキスト",
        )
        self.catalog = CardCatalog((
            CardDefinition(
                QUAON_GERDO_COMBINED_DEFINITION,
                (self.combined_face,),
                (
                    AbilityDefinition(
                        "quaon-attack", QUAON_GERDO_COMBINED_FACE,
                        AbilityKind.TRIGGERED, "攻撃する時、能力テキスト",
                    ),
                ),
            ),
        ))

    def test_discovers_combined_face_ability_once_for_one_composition(self):
        result = discover_quaon_gerdo_effective_triggered_abilities(
            self.state, catalog=self.catalog,
            composition_id="quaon-1", battle_zone_id="battle",
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(tuple(a.ability_id for a in result.abilities), ("quaon-attack",))

    def test_wrong_composition_kind_fails_closed(self):
        wrong = GameState(
            self.state.players, self.state.zones, self.state.active_player_id,
            compositions=(CardComposition(
                "quaon-1", "other", self.component_ids,
                effective_face_id=QUAON_GERDO_COMBINED_FACE, controller_id="p1",
            ),),
        )
        result = discover_quaon_gerdo_effective_triggered_abilities(
            wrong, catalog=self.catalog,
            composition_id="quaon-1", battle_zone_id="battle",
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.abilities, ())

    def test_missing_combined_catalog_definition_fails_closed(self):
        result = discover_quaon_gerdo_effective_triggered_abilities(
            self.state, catalog=CardCatalog(()),
            composition_id="quaon-1", battle_zone_id="battle",
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.abilities, ())

    def test_duplicate_component_family_fails_closed(self):
        cards = self.state.zones[0].cards
        duplicated = GameState(
            self.state.players,
            (ZoneState(
                "battle",
                (
                    cards[0],
                    CardInstance("q2", "dm26rp4-SEC001", "p1"),
                    cards[2],
                    cards[3],
                ),
                None, ZoneKind.BATTLE,
            ),),
            "p1",
            compositions=self.state.compositions,
        )
        result = discover_quaon_gerdo_effective_triggered_abilities(
            duplicated, catalog=self.catalog,
            composition_id="quaon-1", battle_zone_id="battle",
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.abilities, ())

    def test_component_outside_battle_zone_fails_closed(self):
        moved = GameState(
            self.state.players,
            (
                ZoneState("battle", self.state.zones[0].cards[:3], None, ZoneKind.BATTLE),
                ZoneState("grave", (self.state.zones[0].cards[3],), "p1", ZoneKind.GRAVEYARD),
            ),
            "p1",
            compositions=self.state.compositions,
        )
        result = discover_quaon_gerdo_effective_triggered_abilities(
            moved, catalog=self.catalog,
            composition_id="quaon-1", battle_zone_id="battle",
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.abilities, ())


if __name__ == "__main__":
    unittest.main()

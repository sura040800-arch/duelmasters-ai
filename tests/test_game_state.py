import unittest

from duelmasters_ai.game import AuraAttachment, CardComposition, CardInstance, CardLink, CastleFortification, CrossgearAttachment, WeaponAttachment, GameState, PlayerState, TurnContext, TurnStep, ZoneState


class GameStateStructureTests(unittest.TestCase):
    def setUp(self):
        self.players = (PlayerState("p1"), PlayerState("p2"))
        self.card = CardInstance("instance-1", "official-card-id-1", "p1")

    def test_consistent_state_has_no_structural_errors(self):
        state = GameState(
            players=self.players,
            zones=(ZoneState("zone-a", (self.card,), "p1"), ZoneState("zone-b")),
            active_player_id="p1",
        )
        self.assertEqual(state.validate_structure(), ())

    def test_unknown_active_player_is_rejected_structurally(self):
        state = GameState(self.players, (), "p3")
        self.assertIn("active_player_id が players に存在しません", state.validate_structure())

    def test_duplicate_card_instance_is_reported(self):
        state = GameState(
            self.players,
            (ZoneState("zone-a", (self.card,)), ZoneState("zone-b", (self.card,))),
            "p1",
        )
        self.assertTrue(any("card instance_id が重複" in e for e in state.validate_structure()))

    def test_unknown_card_owner_is_reported(self):
        unknown_owner_card = CardInstance("instance-2", "card-2", "p9")
        state = GameState(self.players, (ZoneState("zone-a", (unknown_owner_card,)),), "p1")
        self.assertTrue(any("owner_id が不明" in e for e in state.validate_structure()))

    def test_boolean_revision_is_rejected(self):
        state = GameState(self.players, (), "p1", revision=True)
        self.assertTrue(any("revision" in e for e in state.validate_structure()))

    def test_non_tuple_player_collection_is_rejected(self):
        state = GameState(list(self.players), (), "p1")
        self.assertTrue(any("players" in e for e in state.validate_structure()))

    def test_malformed_player_element_is_rejected_without_exception(self):
        state = GameState((object(),), (), "p1")
        self.assertTrue(any("不正な要素" in e for e in state.validate_structure()))

    def test_hostile_card_and_composition_identifiers_cannot_crash_validation(self):
        class UnsafeString:
            def __str__(self):
                raise RuntimeError("unsafe string conversion")

        card = CardInstance(UnsafeString(), "card-def", "p1")
        composition = CardComposition(
            UnsafeString(), "kind", ("missing-card",),
            (CardLink("missing-card", "also-missing", "relation"),),
        )
        state = GameState(
            self.players, (ZoneState("battle", (card,), "p1"),), "p1",
            compositions=(composition,),
        )
        errors = state.validate_structure()
        self.assertTrue(any("card instance_id" in e for e in errors))
        self.assertTrue(any("composition_id" in e for e in errors))
        self.assertTrue(any("component instance ID" in e for e in errors))

    def test_malformed_zone_identifier_cannot_crash_error_formatting(self):
        class UnsafeString:
            def __str__(self):
                raise RuntimeError("unsafe string conversion")

        zone = ZoneState(UnsafeString(), cards=[], owner_id="unknown-player")
        state = GameState(self.players, (zone,), "p1")
        errors = state.validate_structure()
        self.assertTrue(any("zone_id が空または不正" in e for e in errors))
        self.assertTrue(any("owner_id が不明" in e for e in errors))
        self.assertTrue(any("cards は tuple" in e for e in errors))

    def test_non_boolean_tapped_flag_is_rejected(self):
        malformed = CardInstance("instance-bad", "card-1", "p1", tapped=1)
        state = GameState(self.players, (ZoneState("zone-a", (malformed,)),), "p1")
        self.assertTrue(any("tapped" in e for e in state.validate_structure()))

    def test_non_string_orientation_is_rejected_without_comparing_arbitrary_objects(self):
        class UnsafeEquality:
            def __eq__(self, other):
                raise RuntimeError("unexpected equality comparison")

        malformed = CardInstance(
            "instance-bad", "card-1", "p1", physical_orientation=UnsafeEquality()
        )
        state = GameState(self.players, (ZoneState("zone-a", (malformed,)),), "p1")
        self.assertTrue(any("physical_orientation が不正" in e for e in state.validate_structure()))


    def test_composition_can_record_multiple_physical_cards_without_rules_interpretation(self):
        second = CardInstance("instance-2", "official-card-id-2", "p1")
        composition = CardComposition(
            "assembly-1", "king_cell", ("instance-1", "instance-2"),
            (CardLink("instance-1", "instance-2", "adjacent", "left", "right"),),
        )
        state = GameState(
            self.players, (ZoneState("battle", (self.card, second), "p1"),),
            "p1", compositions=(composition,),
        )
        self.assertEqual(state.validate_structure(), ())

    def test_composition_rejects_unknown_component_instance(self):
        composition = CardComposition("assembly-1", "evolution_stack", ("missing", "instance-1"))
        state = GameState(self.players, (ZoneState("battle", (self.card,), "p1"),),
                          "p1", compositions=(composition,))
        self.assertTrue(any("存在しない物理カード" in e for e in state.validate_structure()))

    def test_composition_rejects_duplicate_component_instance(self):
        composition = CardComposition("assembly-1", "evolution_stack",
                                      ("instance-1", "instance-1"))
        state = GameState(self.players, (ZoneState("battle", (self.card,), "p1"),),
                          "p1", compositions=(composition,))
        self.assertTrue(any("component instance ID が重複" in e for e in state.validate_structure()))

    def test_link_endpoints_must_belong_to_the_composition(self):
        composition = CardComposition(
            "assembly-1", "god_link", ("instance-1",),
            (CardLink("instance-1", "outside", "g_link"),),
        )
        state = GameState(self.players, (ZoneState("battle", (self.card,), "p1"),),
                          "p1", compositions=(composition,))
        self.assertTrue(any("link endpoint が構成カードに含まれていません" in e
                            for e in state.validate_structure()))

    def test_malformed_link_endpoint_is_rejected_without_exception(self):
        composition = CardComposition(
            "assembly-1", "god_link", ("instance-1",),
            (CardLink([], "instance-1", "g_link"),),
        )
        state = GameState(self.players, (ZoneState("battle", (self.card,), "p1"),),
                          "p1", compositions=(composition,))
        self.assertTrue(any("link endpoint が不正" in e for e in state.validate_structure()))

    def test_duplicate_composition_id_is_rejected(self):
        one = CardComposition("assembly", "kind-a", ("instance-1",))
        two = CardComposition("assembly", "kind-b", ("instance-1",))
        state = GameState(self.players, (ZoneState("battle", (self.card,), "p1"),),
                          "p1", compositions=(one, two))
        self.assertTrue(any("composition_id が重複" in e for e in state.validate_structure()))

    def test_non_tuple_compositions_are_rejected(self):
        state = GameState(self.players, (), "p1", compositions=[])
        self.assertTrue(any("compositions は tuple" in e for e in state.validate_structure()))


    def test_aura_attachment_records_multiple_auras_and_order(self):
        aura1 = CardInstance("aura-1", "aura-def-1", "p1")
        aura2 = CardInstance("aura-2", "aura-def-2", "p1")
        state = GameState(
            self.players,
            (ZoneState("battle", (self.card, aura1, aura2), "p1"),),
            "p1",
            aura_attachments=(
                AuraAttachment("aura-1", "instance-1", 0),
                AuraAttachment("aura-2", "instance-1", 1),
            ),
        )
        self.assertEqual(state.validate_structure(), ())

    def test_aura_attachment_rejects_unknown_host(self):
        aura = CardInstance("aura-1", "aura-def-1", "p1")
        state = GameState(
            self.players, (ZoneState("battle", (self.card, aura), "p1"),), "p1",
            aura_attachments=(AuraAttachment("aura-1", "missing-host", 0),),
        )
        self.assertTrue(any("存在しないオーラ装着先" in e for e in state.validate_structure()))

    def test_aura_cannot_be_attached_twice(self):
        aura = CardInstance("aura-1", "aura-def-1", "p1")
        state = GameState(
            self.players, (ZoneState("battle", (self.card, aura), "p1"),), "p1",
            aura_attachments=(
                AuraAttachment("aura-1", "instance-1", 0),
                AuraAttachment("aura-1", "instance-1", 1),
            ),
        )
        self.assertTrue(any("複数回装着" in e for e in state.validate_structure()))

    def test_aura_stack_order_must_be_unique_per_host(self):
        aura1 = CardInstance("aura-1", "aura-def-1", "p1")
        aura2 = CardInstance("aura-2", "aura-def-2", "p1")
        state = GameState(
            self.players, (ZoneState("battle", (self.card, aura1, aura2), "p1"),), "p1",
            aura_attachments=(
                AuraAttachment("aura-1", "instance-1", 0),
                AuraAttachment("aura-2", "instance-1", 0),
            ),
        )
        self.assertTrue(any("重なり順が重複" in e for e in state.validate_structure()))

    def test_aura_attachment_rejects_boolean_order(self):
        aura = CardInstance("aura-1", "aura-def-1", "p1")
        state = GameState(
            self.players, (ZoneState("battle", (self.card, aura), "p1"),), "p1",
            aura_attachments=(AuraAttachment("aura-1", "instance-1", True),),
        )
        self.assertTrue(any("order_index が不正" in e for e in state.validate_structure()))

    def test_crossgear_attachment_is_recorded_without_changing_its_own_phase(self):
        gear = CardInstance("gear-1", "crossgear-def", "p1", tapped=True)
        state = GameState(
            self.players,
            (ZoneState("battle", (self.card, gear), "p1"),),
            "p1",
            crossgear_attachments=(CrossgearAttachment("gear-1", "instance-1"),),
        )
        self.assertEqual(state.validate_structure(), ())
        self.assertTrue(gear.tapped)

    def test_crossgear_cannot_be_attached_to_multiple_creatures(self):
        gear = CardInstance("gear-1", "crossgear-def", "p1")
        host2 = CardInstance("host-2", "creature-def", "p1")
        state = GameState(
            self.players,
            (ZoneState("battle", (self.card, gear, host2), "p1"),),
            "p1",
            crossgear_attachments=(
                CrossgearAttachment("gear-1", "instance-1"),
                CrossgearAttachment("gear-1", "host-2"),
            ),
        )
        self.assertTrue(any("複数のクリーチャー" in e for e in state.validate_structure()))

    def test_crossgear_attachment_rejects_unknown_host(self):
        gear = CardInstance("gear-1", "crossgear-def", "p1")
        state = GameState(
            self.players, (ZoneState("battle", (self.card, gear), "p1"),), "p1",
            crossgear_attachments=(CrossgearAttachment("gear-1", "missing"),),
        )
        self.assertTrue(any("存在しないクロスギア装着先" in e
                            for e in state.validate_structure()))

    def test_multiple_castles_may_fortify_the_same_shield(self):
        castle1 = CardInstance("castle-1", "castle-def-1", "p1")
        castle2 = CardInstance("castle-2", "castle-def-2", "p1")
        state = GameState(
            self.players,
            (ZoneState("shields", (self.card, castle1, castle2), "p1"),),
            "p1",
            castle_fortifications=(
                CastleFortification("castle-1", "instance-1"),
                CastleFortification("castle-2", "instance-1"),
            ),
        )
        self.assertEqual(state.validate_structure(), ())

    def test_castle_fortification_rejects_missing_shield(self):
        castle = CardInstance("castle-1", "castle-def", "p1")
        state = GameState(
            self.players, (ZoneState("shields", (castle,), "p1"),), "p1",
            castle_fortifications=(CastleFortification("castle-1", "missing"),),
        )
        self.assertTrue(any("存在しない要塞化先シールド" in e
                            for e in state.validate_structure()))

    def test_one_castle_cannot_fortify_multiple_shields(self):
        castle = CardInstance("castle-1", "castle-def", "p1")
        shield2 = CardInstance("shield-2", "shield-def", "p1")
        state = GameState(
            self.players, (ZoneState("shields", (self.card, castle, shield2), "p1"),),
            "p1",
            castle_fortifications=(
                CastleFortification("castle-1", "instance-1"),
                CastleFortification("castle-1", "shield-2"),
            ),
        )
        self.assertTrue(any("複数のシールドを要塞化" in e
                            for e in state.validate_structure()))

    def test_weapon_attachment_records_independent_phase(self):
        weapon = CardInstance("weapon-1", "weapon-def", "p1", tapped=True)
        state = GameState(
            self.players, (ZoneState("battle", (self.card, weapon), "p1"),), "p1",
            weapon_attachments=(WeaponAttachment("weapon-1", "instance-1"),),
        )
        self.assertEqual(state.validate_structure(), ())
        self.assertTrue(weapon.tapped)

    def test_weapon_cannot_be_attached_to_multiple_creatures(self):
        weapon = CardInstance("weapon-1", "weapon-def", "p1")
        host2 = CardInstance("host-2", "creature-def", "p1")
        state = GameState(
            self.players, (ZoneState("battle", (self.card, weapon, host2), "p1"),), "p1",
            weapon_attachments=(
                WeaponAttachment("weapon-1", "instance-1"),
                WeaponAttachment("weapon-1", "host-2"),
            ),
        )
        self.assertTrue(any("複数のクリーチャー" in e for e in state.validate_structure()))

    def test_weapon_attachment_rejects_unknown_host(self):
        weapon = CardInstance("weapon-1", "weapon-def", "p1")
        state = GameState(
            self.players, (ZoneState("battle", (self.card, weapon), "p1"),), "p1",
            weapon_attachments=(WeaponAttachment("weapon-1", "missing"),),
        )
        self.assertTrue(any("存在しないウエポン装備先" in e for e in state.validate_structure()))

    def test_negative_revision_is_reported(self):
        state = GameState(self.players, (), "p1", revision=-1)
        self.assertIn("revision は 0 以上である必要があります", state.validate_structure())



    def test_game_identity_is_unique_and_stable_across_revisions(self):
        from dataclasses import replace

        first = GameState(self.players, (), "p1")
        second = GameState(self.players, (), "p1")
        self.assertTrue(first.game_id)
        self.assertNotEqual(first.game_id, second.game_id)
        revised = replace(first, revision=first.revision + 1)
        self.assertEqual(revised.game_id, first.game_id)

    def test_explicit_game_identity_is_preserved_for_replay(self):
        state = GameState(self.players, (), "p1", game_id="replay-game-001")
        self.assertEqual(state.game_id, "replay-game-001")
        self.assertEqual(state.validate_structure(), ())

    def test_turn_context_records_verified_major_step_and_charge_facts(self):
        context = TurnContext(
            turn_number=3,
            turn_player_id="p1",
            step=TurnStep.MANA_CHARGE,
            mana_charges_used=0,
            mana_charge_limit=1,
        )
        state = GameState(self.players, (), "p1", turn_context=context)
        self.assertEqual(state.validate_structure(), ())

    def test_turn_context_allows_unknown_charge_limit_without_authorizing_it(self):
        context = TurnContext(
            turn_number=3,
            turn_player_id="p1",
            step=TurnStep.MANA_CHARGE,
            mana_charges_used=0,
            mana_charge_limit=None,
        )
        state = GameState(self.players, (), "p1", turn_context=context)
        self.assertEqual(state.validate_structure(), ())
        self.assertIsNone(state.turn_context.mana_charge_limit)

    def test_turn_context_rejects_invalid_counters_and_wrong_player(self):
        invalid_contexts = (
            TurnContext(True, "p1", TurnStep.MANA_CHARGE, 0, 1),
            TurnContext(3, "p1", TurnStep.MANA_CHARGE, True, 1),
            TurnContext(3, "p1", TurnStep.MANA_CHARGE, 0, -1),
            TurnContext(3, "p2", TurnStep.MANA_CHARGE, 0, 1),
            TurnContext(3, "p1", TurnStep.MAIN, 2, 1),
        )
        for context in invalid_contexts:
            with self.subTest(context=context):
                state = GameState(self.players, (), "p1", turn_context=context)
                self.assertTrue(state.validate_structure())

    def test_empty_game_identity_is_rejected(self):
        state = GameState(self.players, (), "p1", game_id=" ")
        self.assertIn("game_id は空でない文字列である必要があります",
                      state.validate_structure())

if __name__ == "__main__":
    unittest.main()

import unittest

from duelmasters_ai.game import AuraAttachment, CardComposition, CardInstance, CrossgearAttachment, WeaponAttachment, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules.card_resolution import move_resolved_card
from duelmasters_ai.rules.status import DecisionStatus


class CardResolutionTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("stack", (CardInstance("c1", "def1", "p1"),), "p1", kind=ZoneKind.HAND),
                ZoneState("battle", (), None, kind=ZoneKind.BATTLE),
                ZoneState("graveyard", (), "p1", kind=ZoneKind.GRAVEYARD),
            ),
            "p1",
        )

    def move(self, **kwargs):
        defaults = dict(
            player_id="p1", card_instance_id="c1",
            source_zone_id="stack", destination_zone_id="graveyard",
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            destination_tapped=False,
        )
        defaults.update(kwargs)
        return move_resolved_card(self.state, **defaults)

    def test_moves_only_after_verified_resolution(self):
        result = self.move()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.zones[0].cards, ())
        self.assertEqual(result.game_state.zones[2].cards[0].instance_id, "c1")
        self.assertEqual(self.state.zones[0].cards[0].instance_id, "c1")

    def test_incomplete_resolution_is_rejected(self):
        result = self.move(resolution_complete=False)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_unknown_destination_rule_fails_closed(self):
        result = self.move(destination_rule_checked=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_unauthorized_movement_is_rejected(self):
        result = self.move(movement_authorized=False)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_unknown_movement_authority_fails_closed(self):
        result = self.move(movement_authorization_checked=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_destination_tapped_state_is_explicit(self):
        result = self.move(destination_tapped=True)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertTrue(result.game_state.zones[2].cards[0].tapped)

    def test_single_card_move_fails_closed_for_aura_attachment(self):
        state = GameState(
            self.state.players,
            (
                ZoneState("stack", (CardInstance("c1", "def1", "p1"),
                                    CardInstance("aura", "aura-def", "p1")), "p1", kind=ZoneKind.HAND),
                ZoneState("battle", (), None, kind=ZoneKind.BATTLE),
                ZoneState("graveyard", (), "p1", kind=ZoneKind.GRAVEYARD),
            ),
            "p1", aura_attachments=(AuraAttachment("aura", "c1", 0),),
        )
        result = move_resolved_card(
            state, player_id="p1", card_instance_id="c1",
            source_zone_id="stack", destination_zone_id="graveyard",
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            destination_tapped=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_single_card_move_fails_closed_for_composition_component(self):
        state = GameState(
            self.state.players, self.state.zones, "p1",
            compositions=(CardComposition("stack-1", "evolution", ("c1",)),),
        )
        result = move_resolved_card(
            state, player_id="p1", card_instance_id="c1",
            source_zone_id="stack", destination_zone_id="graveyard",
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            destination_tapped=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_unrelated_composition_and_aura_metadata_are_preserved(self):
        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("stack", (CardInstance("c1", "def1", "p1"),
                                    CardInstance("host", "host-def", "p1"),
                                    CardInstance("aura", "aura-def", "p1"),
                                    CardInstance("weapon", "weapon-def", "p1"),
                                    CardInstance("weapon-host", "host-def", "p1")), "p1", kind=ZoneKind.HAND),
                ZoneState("battle", (), None, kind=ZoneKind.BATTLE),
                ZoneState("graveyard", (), "p1", kind=ZoneKind.GRAVEYARD),
            ),
            "p1",
            compositions=(CardComposition("unrelated", "other", ("host",)),),
            aura_attachments=(AuraAttachment("aura", "host", 0),),
            weapon_attachments=(WeaponAttachment("weapon", "weapon-host"),),
        )
        result = move_resolved_card(
            state, player_id="p1", card_instance_id="c1",
            source_zone_id="stack", destination_zone_id="graveyard",
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            destination_tapped=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.compositions, state.compositions)
        self.assertEqual(result.game_state.aura_attachments, state.aura_attachments)
        self.assertEqual(result.game_state.weapon_attachments, state.weapon_attachments)

    def test_host_leaving_battle_zone_detaches_but_keeps_crossgear_in_battle(self):
        host = CardInstance("host", "creature-def", "p1")
        gear = CardInstance("gear", "crossgear-def", "p1", tapped=True)
        state = GameState(
            self.state.players,
            (
                ZoneState("battle", (host, gear), "p1", kind=ZoneKind.BATTLE),
                ZoneState("graveyard", (), "p1", kind=ZoneKind.GRAVEYARD),
            ),
            "p1",
            crossgear_attachments=(CrossgearAttachment("gear", "host"),),
        )
        result = move_resolved_card(
            state, player_id="p1", card_instance_id="host",
            source_zone_id="battle", destination_zone_id="graveyard",
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            destination_tapped=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        battle = next(z for z in result.game_state.zones if z.zone_id == "battle")
        graveyard = next(z for z in result.game_state.zones if z.zone_id == "graveyard")
        self.assertEqual(tuple(c.instance_id for c in battle.cards), ("gear",))
        self.assertTrue(battle.cards[0].tapped)
        self.assertEqual(tuple(c.instance_id for c in graveyard.cards), ("host",))
        self.assertEqual(result.game_state.crossgear_attachments, ())

    def test_crossgear_moving_to_another_zone_removes_its_attachment(self):
        host = CardInstance("host", "creature-def", "p1")
        gear = CardInstance("gear", "crossgear-def", "p1", tapped=True)
        state = GameState(
            self.state.players,
            (
                ZoneState("battle", (host, gear), "p1", kind=ZoneKind.BATTLE),
                ZoneState("graveyard", (), "p1", kind=ZoneKind.GRAVEYARD),
            ),
            "p1",
            crossgear_attachments=(CrossgearAttachment("gear", "host"),),
        )
        result = move_resolved_card(
            state, player_id="p1", card_instance_id="gear",
            source_zone_id="battle", destination_zone_id="graveyard",
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            destination_tapped=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        battle = next(z for z in result.game_state.zones if z.zone_id == "battle")
        graveyard = next(z for z in result.game_state.zones if z.zone_id == "graveyard")
        self.assertEqual(tuple(c.instance_id for c in battle.cards), ("host",))
        self.assertEqual(tuple(c.instance_id for c in graveyard.cards), ("gear",))
        self.assertEqual(result.game_state.crossgear_attachments, ())


    def test_single_card_move_fails_closed_for_weapon_attachment(self):
        weapon = CardInstance("weapon", "weapon-def", "p1")
        host = CardInstance("host", "creature-def", "p1")
        state = GameState(
            self.state.players,
            (ZoneState("battle", (weapon, host), "p1", kind=ZoneKind.BATTLE),
             ZoneState("graveyard", (), "p1", kind=ZoneKind.GRAVEYARD)),
            "p1", weapon_attachments=(WeaponAttachment("weapon", "host"),),
        )
        result = move_resolved_card(
            state, player_id="p1", card_instance_id="host",
            source_zone_id="battle", destination_zone_id="graveyard",
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            destination_tapped=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_unverified_zone_identity_fails_closed(self):
        state = GameState(
            self.state.players,
            (
                ZoneState("stack", (CardInstance("c1", "def1", "p1"),), "p1"),
                self.state.zones[1],
                self.state.zones[2],
            ),
            "p1",
        )
        result = move_resolved_card(
            state, player_id="p1", card_instance_id="c1",
            source_zone_id="stack", destination_zone_id="graveyard",
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            destination_tapped=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_abyss_card_cannot_move_to_another_zone(self):
        from duelmasters_ai.game import ZoneKind
        state = GameState(
            self.state.players,
            (
                ZoneState("abyss", (CardInstance("c1", "def1", "p1"),), "p1",
                          kind=ZoneKind.ABYSS),
                self.state.zones[1],
                self.state.zones[2],
            ),
            "p1",
        )
        result = move_resolved_card(
            state, player_id="p1", card_instance_id="c1",
            source_zone_id="abyss", destination_zone_id="graveyard",
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            destination_tapped=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, state)

    def test_missing_source_card_is_rejected(self):
        result = self.move(card_instance_id="missing")
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)


    def test_three_cards_move_atomically_to_deck_bottom_in_owner_order(self):
        from duelmasters_ai.rules.card_resolution import move_three_cards_to_deck_bottom_simultaneously

        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("battle", (CardInstance("element", "creature", "p2"),), None, kind=ZoneKind.BATTLE),
                ZoneState("hand", (CardInstance("hand", "spell", "p2"),), "p2", kind=ZoneKind.HAND),
                ZoneState("mana", (CardInstance("mana", "card", "p2", tapped=True, physical_orientation="inverted"),), "p2", kind=ZoneKind.MANA),
                ZoneState("deck", (CardInstance("top", "card", "p2"),), "p2", kind=ZoneKind.DECK),
            ),
            "p1",
        )
        result = move_three_cards_to_deck_bottom_simultaneously(
            state, player_id="p2",
            card_source_pairs=(("element", "battle"), ("hand", "hand"), ("mana", "mana")),
            deck_zone_id="deck",
            bottom_order_card_instance_ids=("mana", "element", "hand"),
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            replacement_effects_checked=True, no_replacement_applies=True,
            zone_identities_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(tuple(c.instance_id for c in result.game_state.zones[3].cards),
                         ("top", "mana", "element", "hand"))
        self.assertEqual(result.game_state.revision, 1)
        self.assertFalse(result.game_state.zones[2].cards)
        moved_mana = next(c for c in result.game_state.zones[3].cards if c.instance_id == "mana")
        self.assertFalse(moved_mana.tapped)
        self.assertEqual(moved_mana.physical_orientation, "vertical")
        self.assertEqual(state.zones[0].cards[0].instance_id, "element")

    def test_three_card_move_fails_closed_when_replacement_status_unknown(self):
        from duelmasters_ai.rules.card_resolution import move_three_cards_to_deck_bottom_simultaneously

        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("battle", (CardInstance("element", "creature", "p2"),), None, kind=ZoneKind.BATTLE),
                ZoneState("hand", (CardInstance("hand", "spell", "p2"),), "p2", kind=ZoneKind.HAND),
                ZoneState("mana", (CardInstance("mana", "card", "p2"),), "p2", kind=ZoneKind.MANA),
                ZoneState("deck", (), "p2", kind=ZoneKind.DECK),
            ), "p1",
        )
        result = move_three_cards_to_deck_bottom_simultaneously(
            state, player_id="p2",
            card_source_pairs=(("element", "battle"), ("hand", "hand"), ("mana", "mana")),
            deck_zone_id="deck",
            bottom_order_card_instance_ids=("element", "hand", "mana"),
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            replacement_effects_checked=False, no_replacement_applies=False,
            zone_identities_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_three_card_move_fails_closed_for_attached_element(self):
        from duelmasters_ai.game import CrossgearAttachment
        from duelmasters_ai.rules.card_resolution import move_three_cards_to_deck_bottom_simultaneously

        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("battle", (CardInstance("element", "creature", "p2"),
                                      CardInstance("gear", "crossgear", "p2")), None, kind=ZoneKind.BATTLE),
                ZoneState("hand", (CardInstance("hand", "spell", "p2"),), "p2", kind=ZoneKind.HAND),
                ZoneState("mana", (CardInstance("mana", "card", "p2"),), "p2", kind=ZoneKind.MANA),
                ZoneState("deck", (), "p2", kind=ZoneKind.DECK),
            ), "p1",
            crossgear_attachments=(CrossgearAttachment("gear", "element"),),
        )
        result = move_three_cards_to_deck_bottom_simultaneously(
            state, player_id="p2",
            card_source_pairs=(("element", "battle"), ("hand", "hand"), ("mana", "mana")),
            deck_zone_id="deck",
            bottom_order_card_instance_ids=("element", "hand", "mana"),
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            replacement_effects_checked=True, no_replacement_applies=True,
            zone_identities_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)


    def test_three_card_move_fails_closed_for_unverified_face_state(self):
        from duelmasters_ai.rules.card_resolution import move_three_cards_to_deck_bottom_simultaneously

        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("battle", (CardInstance("element", "creature", "p2"),), None, kind=ZoneKind.BATTLE),
                ZoneState("hand", (CardInstance("hand", "spell", "p2"),), "p2", kind=ZoneKind.HAND),
                ZoneState("mana", (CardInstance("mana", "card", "p2", current_face_id="alt"),), "p2", kind=ZoneKind.MANA),
                ZoneState("deck", (), "p2", kind=ZoneKind.DECK),
            ), "p1",
        )
        result = move_three_cards_to_deck_bottom_simultaneously(
            state, player_id="p2",
            card_source_pairs=(("element", "battle"), ("hand", "hand"), ("mana", "mana")),
            deck_zone_id="deck",
            bottom_order_card_instance_ids=("element", "hand", "mana"),
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            replacement_effects_checked=True, no_replacement_applies=True,
            zone_identities_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)


    def test_single_card_move_rejects_non_boolean_confirmation_values(self):
        for field, value in (
            ("resolution_complete", 1),
            ("destination_rule_checked", "yes"),
            ("movement_authorization_checked", 1),
            ("movement_authorized", "true"),
            ("destination_tapped", 0),
        ):
            with self.subTest(field=field):
                result = self.move(**{field: value})
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertEqual(result.game_state, self.state)

    def test_single_card_move_rejects_malformed_identifiers_without_exception(self):
        for field, value in (
            ("player_id", None),
            ("card_instance_id", 1),
            ("source_zone_id", None),
            ("destination_zone_id", []),
        ):
            with self.subTest(field=field):
                result = self.move(**{field: value})
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertEqual(result.game_state, self.state)

    def test_single_card_move_rejects_missing_or_wrong_game_state(self):
        args = dict(
            player_id="p1", card_instance_id="c1",
            source_zone_id="stack", destination_zone_id="graveyard",
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            destination_tapped=False,
        )
        for invalid_state in (None, object()):
            with self.subTest(state=type(invalid_state).__name__):
                result = move_resolved_card(invalid_state, **args)
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(result.game_state, invalid_state)



    def test_batch_move_rejects_non_boolean_confirmation_values(self):
        from duelmasters_ai.rules.card_resolution import move_three_cards_to_deck_bottom_simultaneously

        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("battle", (CardInstance("element", "creature", "p2"),), None, kind=ZoneKind.BATTLE),
                ZoneState("hand", (CardInstance("hand", "spell", "p2"),), "p2", kind=ZoneKind.HAND),
                ZoneState("mana", (CardInstance("mana", "card", "p2"),), "p2", kind=ZoneKind.MANA),
                ZoneState("deck", (), "p2", kind=ZoneKind.DECK),
            ), "p1",
        )
        defaults = dict(
            player_id="p2",
            card_source_pairs=(("element", "battle"), ("hand", "hand"), ("mana", "mana")),
            deck_zone_id="deck",
            bottom_order_card_instance_ids=("element", "hand", "mana"),
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            replacement_effects_checked=True, no_replacement_applies=True,
            zone_identities_checked=True,
        )
        for field in (
            "resolution_complete", "destination_rule_checked",
            "movement_authorization_checked", "movement_authorized",
            "replacement_effects_checked", "no_replacement_applies",
            "zone_identities_checked",
        ):
            with self.subTest(field=field):
                args = dict(defaults)
                args[field] = 1
                result = move_three_cards_to_deck_bottom_simultaneously(state, **args)
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertEqual(result.game_state, state)

    def test_batch_move_rejects_missing_or_wrong_game_state(self):
        from duelmasters_ai.rules.card_resolution import move_three_cards_to_deck_bottom_simultaneously

        args = dict(
            player_id="p2",
            card_source_pairs=(("element", "battle"), ("hand", "hand"), ("mana", "mana")),
            deck_zone_id="deck",
            bottom_order_card_instance_ids=("element", "hand", "mana"),
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            replacement_effects_checked=True, no_replacement_applies=True,
            zone_identities_checked=True,
        )
        for invalid_state in (None, object()):
            with self.subTest(state=type(invalid_state).__name__):
                result = move_three_cards_to_deck_bottom_simultaneously(invalid_state, **args)
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(result.game_state, invalid_state)



if __name__ == "__main__":
    unittest.main()


class ShieldBreakMovementTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("attacker"), PlayerState("defender")),
            (
                ZoneState("shields", (
                    CardInstance("s1", "spell-trigger", "defender"),
                    CardInstance("s2", "spell-back", "defender"),
                ), "defender", kind=ZoneKind.SHIELD),
                ZoneState("hand", (), "defender", kind=ZoneKind.HAND),
                ZoneState("grave", (), "defender", kind=ZoneKind.GRAVEYARD),
            ),
            "attacker",
        )

    def move(self, **overrides):
        from duelmasters_ai.rules.card_resolution import move_broken_shields_after_declarations
        args = dict(
            defender_id="defender", shield_zone_id="shields",
            hand_zone_id="hand", graveyard_zone_id="grave",
            selected_shield_instance_ids=("s1", "s2"),
            destination_by_shield=(("s1", "hand"), ("s2", "grave")),
            s_back_shield_instance_ids=("s2",), s_back_declarations_verified=True,
            expected_state_revision=0, declarations_complete=True,
            replacement_effects_checked=True, no_unresolved_replacement=True,
            zone_identities_checked=True,
        )
        args.update(overrides)
        return move_broken_shields_after_declarations(self.state, **args)

    def test_moves_broken_shields_atomically_and_supports_verified_s_back_destination(self):
        result = self.move()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        zones = {z.zone_id: z for z in result.game_state.zones}
        self.assertEqual(tuple(c.instance_id for c in zones["shields"].cards), ())
        self.assertEqual(tuple(c.instance_id for c in zones["hand"].cards), ("s1",))
        self.assertEqual(tuple(c.instance_id for c in zones["grave"].cards), ("s2",))
        self.assertEqual(result.game_state.revision, 1)
        self.assertEqual(tuple(c.instance_id for c in self.state.zones[0].cards), ("s1", "s2"))

    def test_refuses_movement_before_declarations_complete(self):
        result = self.move(declarations_complete=False)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_refuses_unresolved_replacement_effects(self):
        result = self.move(no_unresolved_replacement=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_refuses_stale_revision_or_missing_shield_destination(self):
        stale = self.move(expected_state_revision=1)
        self.assertEqual(stale.decision.status, DecisionStatus.UNKNOWN)
        missing = self.move(destination_by_shield=(("s1", "hand"),))
        self.assertEqual(missing.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(missing.game_state, self.state)

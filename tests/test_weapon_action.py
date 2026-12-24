import unittest
from duelmasters_ai.game import CardCatalog, CardDefinition, CardFaceDefinition, CardInstance, GameState, PlayerState, ZoneKind, ZoneState, WeaponAttachment
from duelmasters_ai.rules.weapon_action import (attach_dragheart_weapon, detach_weapon_after_host_departure, resolve_single_weapon_state_based_action)
from duelmasters_ai.rules.status import DecisionStatus

class WeaponActionTests(unittest.TestCase):
    def setUp(self):
        self.weapon = CardInstance("weapon", "weapon-def", "p1", tapped=True)
        self.host = CardInstance("host", "creature-def", "p1")
        self.state = GameState((PlayerState("p1"), PlayerState("p2")), (ZoneState("battle", (self.weapon, self.host), "p1", ZoneKind.BATTLE),), "p1")
        self.catalog = CardCatalog((CardDefinition("weapon-def", (CardFaceDefinition("weapon", "ドラグハート・ウエポン", ("ウエポン",)),)), CardDefinition("creature-def", (CardFaceDefinition("creature", "クリーチャー", ("クリーチャー",)),))))
    def run_attach(self, **kwargs):
        args = dict(card_catalog=self.catalog, weapon_instance_id="weapon", host_instance_id="host", battle_zone_id="battle", dragheart_entry_authorized=True, host_is_creature_verified=True)
        args.update(kwargs)
        return attach_dragheart_weapon(self.state, **args)
    def test_verified_attachment_preserves_independent_phase(self):
        r = self.run_attach()
        self.assertEqual(r.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(r.game_state.weapon_attachments, (WeaponAttachment("weapon", "host"),))
        self.assertTrue(r.game_state.zones[0].cards[0].tapped)
    def test_attachment_requires_verified_battle_zone_kind(self):
        wrong = GameState(
            self.state.players,
            (ZoneState("battle", (self.weapon, self.host), "p1", ZoneKind.HAND),),
            "p1",
        )
        result = attach_dragheart_weapon(
            wrong, card_catalog=self.catalog, weapon_instance_id="weapon",
            host_instance_id="host", battle_zone_id="battle",
            dragheart_entry_authorized=True, host_is_creature_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, wrong)

    def test_unverified_entry_fails_closed(self):
        r = self.run_attach(dragheart_entry_authorized=False)
        self.assertEqual(r.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(r.game_state, self.state)
    def test_unverified_host_fails_closed(self):
        self.assertEqual(self.run_attach(host_is_creature_verified=False).decision.status, DecisionStatus.UNKNOWN)
    def test_non_weapon_is_illegal(self):
        cat = CardCatalog((CardDefinition("weapon-def", (CardFaceDefinition("x", "呪文", ("呪文",)),)), self.catalog.definitions[1]))
        r = attach_dragheart_weapon(self.state, card_catalog=cat, weapon_instance_id="weapon", host_instance_id="host", battle_zone_id="battle", dragheart_entry_authorized=True, host_is_creature_verified=True)
        self.assertEqual(r.decision.status, DecisionStatus.ILLEGAL)
    def test_non_creature_host_is_illegal(self):
        cat = CardCatalog(self.catalog.definitions + (CardDefinition("spell-def", (CardFaceDefinition("x", "呪文", ("呪文",)),)),))
        state = GameState(self.state.players, (ZoneState("battle", (self.weapon, CardInstance("spell", "spell-def", "p1")), "p1", ZoneKind.BATTLE),), "p1")
        r = attach_dragheart_weapon(state, card_catalog=cat, weapon_instance_id="weapon", host_instance_id="spell", battle_zone_id="battle", dragheart_entry_authorized=True, host_is_creature_verified=True)
        self.assertEqual(r.decision.status, DecisionStatus.ILLEGAL)
    def test_multi_face_weapon_is_unknown(self):
        cat = CardCatalog((CardDefinition("weapon-def", (CardFaceDefinition("a", "面1", ("ウエポン",)), CardFaceDefinition("b", "面2", ("クリーチャー",)))), self.catalog.definitions[1]))
        r = attach_dragheart_weapon(self.state, card_catalog=cat, weapon_instance_id="weapon", host_instance_id="host", battle_zone_id="battle", dragheart_entry_authorized=True, host_is_creature_verified=True)
        self.assertEqual(r.decision.status, DecisionStatus.UNKNOWN)

    def test_multi_face_weapon_uses_recorded_active_face(self):
        weapon_def = CardDefinition("weapon-def", (CardFaceDefinition("weapon", "装備面", ("ウエポン",)), CardFaceDefinition("creature", "龍解後", ("クリーチャー",))))
        cat = CardCatalog((weapon_def, self.catalog.definitions[1]))
        weapon = CardInstance("weapon", "weapon-def", "p1", current_face_id="weapon")
        state = GameState(self.state.players, (ZoneState("battle", (weapon, self.host), "p1", ZoneKind.BATTLE),), "p1")
        result = attach_dragheart_weapon(state, card_catalog=cat, weapon_instance_id="weapon", host_instance_id="host", battle_zone_id="battle", dragheart_entry_authorized=True, host_is_creature_verified=True)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        wrong_face = CardInstance("weapon", "weapon-def", "p1", current_face_id="creature")
        wrong_state = GameState(self.state.players, (ZoneState("battle", (wrong_face, self.host), "p1", ZoneKind.BATTLE),), "p1")
        result_wrong = attach_dragheart_weapon(wrong_state, card_catalog=cat, weapon_instance_id="weapon", host_instance_id="host", battle_zone_id="battle", dragheart_entry_authorized=True, host_is_creature_verified=True)
        self.assertEqual(result_wrong.decision.status, DecisionStatus.ILLEGAL)
    def test_detach_after_host_departure_keeps_weapon_in_battle_zone(self):
        host_elsewhere = ZoneState("graveyard", (self.host,), "p1", ZoneKind.GRAVEYARD)
        battle = ZoneState("battle", (self.weapon,), "p1", ZoneKind.BATTLE)
        state = GameState(self.state.players, (battle, host_elsewhere), "p1",
                          weapon_attachments=(WeaponAttachment("weapon", "host"),))
        result = detach_weapon_after_host_departure(
            state, weapon_instance_id="weapon", host_instance_id="host",
            battle_zone_id="battle", host_departure_committed=True,
            replacement_effects_checked=True)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.weapon_attachments, ())
        self.assertEqual(result.game_state.zones[0].cards, (self.weapon,))

    def test_detach_requires_verified_battle_zone_kind(self):
        state = GameState(self.state.players, (
            ZoneState("battle", (self.weapon,), "p1", ZoneKind.HAND),
            ZoneState("graveyard", (self.host,), "p1", ZoneKind.GRAVEYARD),
        ), "p1", weapon_attachments=(WeaponAttachment("weapon", "host"),))
        result = detach_weapon_after_host_departure(
            state, weapon_instance_id="weapon", host_instance_id="host",
            battle_zone_id="battle", host_departure_committed=True,
            replacement_effects_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_detach_requires_committed_host_departure(self):
        state = GameState(self.state.players, self.state.zones, "p1",
                          weapon_attachments=(WeaponAttachment("weapon", "host"),))
        result = detach_weapon_after_host_departure(
            state, weapon_instance_id="weapon", host_instance_id="host",
            battle_zone_id="battle", host_departure_committed=False,
            replacement_effects_checked=True)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_single_weapon_moves_to_graveyard_then_super_dimension(self):
        state = GameState(self.state.players, (
            ZoneState("battle", (self.weapon,), "p1", ZoneKind.BATTLE),
            ZoneState("graveyard", (), "p1", ZoneKind.GRAVEYARD),
            ZoneState("superdim", (), "p1", ZoneKind.SUPER_DIMENSION),
        ), "p1")
        result = resolve_single_weapon_state_based_action(
            state, weapon_instance_id="weapon", battle_zone_id="battle",
            graveyard_zone_id="graveyard", super_dimension_zone_id="superdim",
            single_weapon_condition_verified=True, graveyard_replacement_checked=True)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        zones = {z.zone_id: z for z in result.game_state.zones}
        self.assertEqual(zones["battle"].cards, ())
        self.assertEqual(zones["graveyard"].cards, ())
        self.assertEqual(zones["superdim"].cards, (self.weapon,))
        self.assertEqual(result.events, ("weapon_put_into_graveyard", "dragheart_returned_to_super_dimension"))

    def test_single_weapon_requires_verified_all_zone_kinds(self):
        state = GameState(self.state.players, (
            ZoneState("battle", (self.weapon,), "p1", ZoneKind.BATTLE),
            ZoneState("graveyard", (), "p1", ZoneKind.HAND),
            ZoneState("superdim", (), "p1", ZoneKind.SUPER_DIMENSION),
        ), "p1")
        result = resolve_single_weapon_state_based_action(
            state, weapon_instance_id="weapon", battle_zone_id="battle",
            graveyard_zone_id="graveyard", super_dimension_zone_id="superdim",
            single_weapon_condition_verified=True, graveyard_replacement_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_single_weapon_does_not_process_without_sba_confirmation(self):
        state = GameState(self.state.players, (
            ZoneState("battle", (self.weapon,), ZoneKind.BATTLE),
            ZoneState("graveyard", (), "p1", ZoneKind.GRAVEYARD),
            ZoneState("superdim", (), "p1", ZoneKind.SUPER_DIMENSION),
        ), "p1")
        result = resolve_single_weapon_state_based_action(
            state, weapon_instance_id="weapon", battle_zone_id="battle",
            graveyard_zone_id="graveyard", super_dimension_zone_id="superdim",
            single_weapon_condition_verified=False, graveyard_replacement_checked=True)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_single_weapon_with_replacement_effect_fails_closed(self):
        state = GameState(self.state.players, (
            ZoneState("battle", (self.weapon,), ZoneKind.BATTLE),
            ZoneState("graveyard", (), "p1", ZoneKind.GRAVEYARD),
            ZoneState("superdim", (), "p1", ZoneKind.SUPER_DIMENSION),
        ), "p1")
        result = resolve_single_weapon_state_based_action(
            state, weapon_instance_id="weapon", battle_zone_id="battle",
            graveyard_zone_id="graveyard", super_dimension_zone_id="superdim",
            single_weapon_condition_verified=True, graveyard_replacement_checked=True,
            graveyard_replacement_present=True)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_attached_weapon_cannot_be_processed_as_single(self):
        state = GameState(self.state.players, (
            ZoneState("battle", (self.weapon, self.host), "p1", ZoneKind.BATTLE),
            ZoneState("graveyard", (), "p1", ZoneKind.GRAVEYARD),
            ZoneState("superdim", (), "p1", ZoneKind.SUPER_DIMENSION),
        ), "p1", weapon_attachments=(WeaponAttachment("weapon", "host"),))
        result = resolve_single_weapon_state_based_action(
            state, weapon_instance_id="weapon", battle_zone_id="battle",
            graveyard_zone_id="graveyard", super_dimension_zone_id="superdim",
            single_weapon_condition_verified=True, graveyard_replacement_checked=True)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

if __name__ == "__main__":
    unittest.main()

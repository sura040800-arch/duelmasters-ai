import unittest
from duelmasters_ai.game import CardCatalog, CardDefinition, CardFaceDefinition, CardInstance, GameState, PlayerState, ZoneState, WeaponAttachment
from duelmasters_ai.rules.weapon_action import attach_dragheart_weapon
from duelmasters_ai.rules.status import DecisionStatus

class WeaponActionTests(unittest.TestCase):
    def setUp(self):
        self.weapon = CardInstance("weapon", "weapon-def", "p1", tapped=True)
        self.host = CardInstance("host", "creature-def", "p1")
        self.state = GameState((PlayerState("p1"), PlayerState("p2")), (ZoneState("battle", (self.weapon, self.host), "p1"),), "p1")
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
        state = GameState(self.state.players, (ZoneState("battle", (self.weapon, CardInstance("spell", "spell-def", "p1")), "p1"),), "p1")
        r = attach_dragheart_weapon(state, card_catalog=cat, weapon_instance_id="weapon", host_instance_id="spell", battle_zone_id="battle", dragheart_entry_authorized=True, host_is_creature_verified=True)
        self.assertEqual(r.decision.status, DecisionStatus.ILLEGAL)
    def test_multi_face_weapon_is_unknown(self):
        cat = CardCatalog((CardDefinition("weapon-def", (CardFaceDefinition("a", "面1", ("ウエポン",)), CardFaceDefinition("b", "面2", ("クリーチャー",)))), self.catalog.definitions[1]))
        r = attach_dragheart_weapon(self.state, card_catalog=cat, weapon_instance_id="weapon", host_instance_id="host", battle_zone_id="battle", dragheart_entry_authorized=True, host_is_creature_verified=True)
        self.assertEqual(r.decision.status, DecisionStatus.UNKNOWN)

if __name__ == "__main__":
    unittest.main()

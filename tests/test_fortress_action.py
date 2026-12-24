import unittest
from duelmasters_ai.game import CardCatalog, CardDefinition, CardFaceDefinition, CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules.fortress_action import deploy_dragheart_fortress
from duelmasters_ai.rules.status import DecisionStatus

class FortressActionTests(unittest.TestCase):
    def setUp(self):
        self.fortress = CardInstance("fortress", "fortress-def", "p1")
        self.state = GameState((PlayerState("p1"), PlayerState("p2")), (ZoneState("superdim", (self.fortress,), "p1", ZoneKind.SUPER_DIMENSION), ZoneState("battle", (), None, ZoneKind.BATTLE)), "p1")
        self.catalog = CardCatalog((CardDefinition("fortress-def", (CardFaceDefinition("fortress", "ドラグハート・フォートレス", ("フォートレス",)),)),))
    def deploy(self, **kwargs):
        args = dict(card_catalog=self.catalog, fortress_instance_id="fortress", super_dimension_zone_id="superdim", battle_zone_id="battle", dragheart_entry_authorized=True, fortress_face_verified=True)
        args.update(kwargs)
        return deploy_dragheart_fortress(self.state, **args)
    def test_fortress_enters_battle_sideways_but_untapped(self):
        r = self.deploy()
        self.assertEqual(r.decision.status, DecisionStatus.LEGAL)
        card = next(z for z in r.game_state.zones if z.zone_id == "battle").cards[0]
        self.assertFalse(card.tapped)
        self.assertEqual(card.physical_orientation, "horizontal")
    def test_deployment_requires_verified_super_dimension_and_battle_zones(self):
        wrong_source = GameState(
            self.state.players,
            (
                ZoneState("superdim", (self.fortress,), "p1", ZoneKind.HAND),
                ZoneState("battle", (), None, ZoneKind.BATTLE),
            ),
            "p1",
        )
        wrong_destination = GameState(
            self.state.players,
            (
                ZoneState("superdim", (self.fortress,), "p1", ZoneKind.SUPER_DIMENSION),
                ZoneState("battle", (), None, ZoneKind.GRAVEYARD),
            ),
            "p1",
        )
        kwargs = dict(
            card_catalog=self.catalog, fortress_instance_id="fortress",
            super_dimension_zone_id="superdim", battle_zone_id="battle",
            dragheart_entry_authorized=True, fortress_face_verified=True,
        )
        self.assertEqual(deploy_dragheart_fortress(wrong_source, **kwargs).decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(deploy_dragheart_fortress(wrong_destination, **kwargs).decision.status, DecisionStatus.UNKNOWN)

    def test_fortress_can_exist_alone(self):
        r = self.deploy()
        self.assertEqual(r.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(r.game_state.validate_structure(), ())
    def test_unverified_entry_or_face_fails_closed(self):
        self.assertEqual(self.deploy(dragheart_entry_authorized=False).decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(self.deploy(fortress_face_verified=False).decision.status, DecisionStatus.UNKNOWN)
    def test_non_fortress_definition_is_illegal(self):
        cat = CardCatalog((CardDefinition("fortress-def", (CardFaceDefinition("x", "呪文", ("呪文",)),)),))
        r = deploy_dragheart_fortress(self.state, card_catalog=cat, fortress_instance_id="fortress", super_dimension_zone_id="superdim", battle_zone_id="battle", dragheart_entry_authorized=True, fortress_face_verified=True)
        self.assertEqual(r.decision.status, DecisionStatus.ILLEGAL)
    def test_multi_face_fortress_uses_only_recorded_active_face(self):
        multi = CardDefinition("fortress-def", (CardFaceDefinition("fortress", "要塞面", ("フォートレス",)), CardFaceDefinition("creature", "龍解後", ("クリーチャー",))))
        state = GameState(self.state.players, (ZoneState("superdim", (CardInstance("fortress", "fortress-def", "p1", current_face_id="creature"),), "p1", ZoneKind.SUPER_DIMENSION), ZoneState("battle", (), None, ZoneKind.BATTLE)), "p1")
        result = deploy_dragheart_fortress(state, card_catalog=CardCatalog((multi,)), fortress_instance_id="fortress", super_dimension_zone_id="superdim", battle_zone_id="battle", dragheart_entry_authorized=True, fortress_face_verified=True)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        state_unknown = GameState(self.state.players, (ZoneState("superdim", (self.fortress,), "p1", ZoneKind.SUPER_DIMENSION), ZoneState("battle", (), None, ZoneKind.BATTLE)), "p1")
        result_unknown = deploy_dragheart_fortress(state_unknown, card_catalog=CardCatalog((multi,)), fortress_instance_id="fortress", super_dimension_zone_id="superdim", battle_zone_id="battle", dragheart_entry_authorized=True, fortress_face_verified=True)
        self.assertEqual(result_unknown.decision.status, DecisionStatus.UNKNOWN)
    def test_card_must_be_in_owner_super_dimension_zone(self):
        state = GameState(self.state.players, (ZoneState("superdim", (self.fortress,), "p2", ZoneKind.SUPER_DIMENSION), ZoneState("battle", (), None, ZoneKind.BATTLE)), "p1")
        r = deploy_dragheart_fortress(state, card_catalog=self.catalog, fortress_instance_id="fortress", super_dimension_zone_id="superdim", battle_zone_id="battle", dragheart_entry_authorized=True, fortress_face_verified=True)
        self.assertEqual(r.decision.status, DecisionStatus.UNKNOWN)

if __name__ == "__main__":
    unittest.main()

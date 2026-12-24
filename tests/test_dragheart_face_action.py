import unittest

from duelmasters_ai.game import (
    CardCatalog, CardDefinition, CardFaceDefinition, CardInstance,
    GameState, PlayerState, ZoneKind, ZoneState, WeaponAttachment,
)
from duelmasters_ai.rules.dragheart_face_action import transform_dragheart_by_dragonbreak
from duelmasters_ai.rules.status import DecisionStatus


class DragonbreakTests(unittest.TestCase):
    def setUp(self):
        self.players = (PlayerState("p1"), PlayerState("p2"))
        self.definition = CardDefinition("dh", (
            CardFaceDefinition("weapon", "武器面", ("ウエポン",)),
            CardFaceDefinition("creature", "龍解面", ("クリーチャー",)),
        ))
        self.catalog = CardCatalog((self.definition,))
        self.card = CardInstance("dh-1", "dh", "p1", tapped=True,
                                 physical_orientation="horizontal",
                                 current_face_id="weapon")
        self.state = GameState(self.players, (
            ZoneState("battle", (self.card,), "p1", ZoneKind.BATTLE),
        ), "p1")

    def run_break(self, state=None, **kwargs):
        args = dict(card_catalog=self.catalog, card_instance_id="dh-1",
                    battle_zone_id="battle", target_face_id="creature",
                    dragonbreak_resolution_verified=True)
        args.update(kwargs)
        return transform_dragheart_by_dragonbreak(state or self.state, **args)

    def test_dragonbreak_changes_face_but_preserves_phase(self):
        result = self.run_break()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        card = result.game_state.zones[0].cards[0]
        self.assertEqual(card.current_face_id, "creature")
        self.assertTrue(card.tapped)
        self.assertEqual(card.physical_orientation, "horizontal")

    def test_untapped_weapon_becomes_untapped_creature_without_untap_event(self):
        card = CardInstance("dh-1", "dh", "p1", tapped=False,
                            physical_orientation="horizontal", current_face_id="weapon")
        state = GameState(self.players, (ZoneState("battle", (card,), "p1", ZoneKind.BATTLE),), "p1")
        result = self.run_break(state=state)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        transformed = result.game_state.zones[0].cards[0]
        self.assertFalse(transformed.tapped)
        self.assertEqual(transformed.physical_orientation, "vertical")
        self.assertNotIn("card_untapped", result.events)

    def test_attached_weapon_detaches_when_it_becomes_creature(self):
        host = CardInstance("host", "host-def", "p1")
        state = GameState(self.players, (
            ZoneState("battle", (self.card, host), "p1", ZoneKind.BATTLE),
        ), "p1", weapon_attachments=(WeaponAttachment("dh-1", "host"),))
        result = self.run_break(state=state)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.weapon_attachments, ())
        self.assertIn("weapon_attachment_detached_on_dragonbreak", result.events)


    def test_dragonbreak_requires_verified_battle_zone_kind(self):
        state = GameState(self.players, (
            ZoneState("battle", (self.card,), "p1", ZoneKind.DECK),
        ), "p1")
        result = self.run_break(state=state)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_unverified_dragonbreak_fails_closed(self):
        result = self.run_break(dragonbreak_resolution_verified=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_unknown_active_face_fails_closed(self):
        card = CardInstance("dh-1", "dh", "p1")
        state = GameState(self.players, (ZoneState("battle", (card,), "p1", ZoneKind.BATTLE),), "p1")
        result = self.run_break(state=state)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_non_creature_target_is_illegal(self):
        catalog = CardCatalog((CardDefinition("dh", (
            CardFaceDefinition("weapon", "武器面", ("ウエポン",)),
            CardFaceDefinition("spell", "呪文面", ("呪文",)),
        )),))
        result = self.run_break(card_catalog=catalog, target_face_id="spell")
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_non_dragheart_source_is_illegal(self):
        catalog = CardCatalog((CardDefinition("dh", (
            CardFaceDefinition("spell", "呪文面", ("呪文",)),
            CardFaceDefinition("creature", "クリーチャー面", ("クリーチャー",)),
        )),))
        card = CardInstance("dh-1", "dh", "p1", current_face_id="spell")
        state = GameState(self.players, (ZoneState("battle", (card,), "p1", ZoneKind.BATTLE),), "p1")
        result = self.run_break(state=state, card_catalog=catalog)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)


if __name__ == "__main__":
    unittest.main()

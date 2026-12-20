import unittest

from duelmasters_ai.game import (
    AbilityDefinition, AbilityKind, CardCatalog, CardDefinition,
    CardFaceDefinition, CardInstance, GameState, PlayerState, ZoneState,
    WeaponAttachment,
)
from duelmasters_ai.rules.dragon_escape_action import apply_dragon_escape_replacement
from duelmasters_ai.rules.status import DecisionStatus


class DragonEscapeTests(unittest.TestCase):
    def setUp(self):
        self.players = (PlayerState("p1"), PlayerState("p2"))
        self.definition = CardDefinition(
            "dragonheart",
            (
                CardFaceDefinition("creature", "龍回避クリーチャー", ("クリーチャー",), cost=8),
                CardFaceDefinition("fortress", "龍回避フォートレス", ("フォートレス",), cost=4),
            ),
            (AbilityDefinition("escape", "creature", AbilityKind.TRIGGERED,
                               "龍回避：このクリーチャーが離れる時、かわりにフォートレス側に裏返す。"),),
        )
        self.catalog = CardCatalog((self.definition,))
        self.card = CardInstance("dh", "dragonheart", "p1", tapped=True,
                                 current_face_id="creature")
        self.state = GameState(self.players, (
            ZoneState("battle", (self.card,), "p1"),
        ), "p1")

    def run_escape(self, state=None, **kwargs):
        args = dict(
            card_catalog=self.catalog, card_instance_id="dh",
            battle_zone_id="battle", target_face_id="fortress",
            dragon_escape_ability_id="escape",
            would_leave_event_verified=True,
            dragon_escape_condition_verified=True,
            selected_in_replacement_window=True,
            event_already_replaced=False,
        )
        args.update(kwargs)
        return apply_dragon_escape_replacement(state or self.state, **args)

    def test_fortress_face_replaces_leave_and_stays_in_battle(self):
        result = self.run_escape()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        card = result.game_state.zones[0].cards[0]
        self.assertEqual(card.current_face_id, "fortress")
        self.assertTrue(card.tapped)
        self.assertEqual(card.physical_orientation, "vertical")
        self.assertIn("dragon_escape_replaced_would_leave_event", result.events)

    def test_attached_weapon_is_detached_for_later_sba(self):
        weapon = CardInstance("weapon", "weapon-def", "p1")
        weapon_def = CardDefinition("weapon-def", (
            CardFaceDefinition("weapon", "ウエポン", ("ウエポン",), cost=3),
        ))
        state = GameState(self.players, (
            ZoneState("battle", (self.card, weapon), "p1"),
        ), "p1", weapon_attachments=(WeaponAttachment("weapon", "dh"),))
        catalog = CardCatalog((self.definition, weapon_def))
        result = self.run_escape(state=state, card_catalog=catalog)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.weapon_attachments, ())
        self.assertIn("attached_weapons_detached_pending_state_based_action", result.events)
        self.assertIn("weapon", [c.instance_id for c in result.game_state.zones[0].cards])

    def test_unverified_would_leave_event_fails_closed(self):
        result = self.run_escape(would_leave_event_verified=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_unselected_replacement_fails_closed(self):
        result = self.run_escape(selected_in_replacement_window=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_already_replaced_event_cannot_chain(self):
        result = self.run_escape(event_already_replaced=True)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_target_must_have_lower_cost(self):
        expensive = CardDefinition("dragonheart", (
            CardFaceDefinition("creature", "龍回避クリーチャー", ("クリーチャー",), cost=4),
            CardFaceDefinition("fortress", "フォートレス", ("フォートレス",), cost=4),
        ), self.definition.abilities)
        result = self.run_escape(card_catalog=CardCatalog((expensive,)))
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_missing_dragon_escape_ability_fails_closed(self):
        no_ability = CardDefinition("dragonheart", self.definition.faces)
        result = self.run_escape(card_catalog=CardCatalog((no_ability,)))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_weapon_face_requires_verified_creature_host(self):
        weapon_face = CardFaceDefinition("weapon", "ウエポン面", ("ウエポン",), cost=3)
        definition = CardDefinition("dragonheart", self.definition.faces + (weapon_face,),
                                    self.definition.abilities)
        result = self.run_escape(card_catalog=CardCatalog((definition,)),
                                 target_face_id="weapon")
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_weapon_face_attaches_to_verified_creature(self):
        weapon_face = CardFaceDefinition("weapon", "ウエポン面", ("ウエポン",), cost=3)
        definition = CardDefinition("dragonheart", self.definition.faces + (weapon_face,),
                                    self.definition.abilities)
        host_def = CardDefinition("host-def", (
            CardFaceDefinition("creature", "装備先", ("クリーチャー",), cost=5),
        ))
        host = CardInstance("host", "host-def", "p1")
        state = GameState(self.players, (
            ZoneState("battle", (self.card, host), "p1"),
        ), "p1")
        result = self.run_escape(state=state, card_catalog=CardCatalog((definition, host_def)),
                                 target_face_id="weapon", weapon_host_instance_id="host",
                                 weapon_host_verified=True)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.weapon_attachments,
                         (WeaponAttachment("dh", "host"),))
        card = result.game_state.zones[0].cards[0]
        self.assertFalse(card.tapped)
        self.assertEqual(card.physical_orientation, "horizontal")


if __name__ == "__main__":
    unittest.main()

import unittest

from duelmasters_ai.game import (
    CardCatalog, CardDefinition, CardFaceDefinition, CardInstance,
    CrossgearAttachment, GameState, PlayerState, ZoneKind, ZoneState,
)
from duelmasters_ai.rules.crossgear_action import cross_crossgear
from duelmasters_ai.rules.status import DecisionStatus


class CrossgearActionTests(unittest.TestCase):
    def setUp(self):
        self.gear = CardInstance("gear", "gear-def", "p1", tapped=True)
        self.host1 = CardInstance("host-1", "creature-def", "p1")
        self.host2 = CardInstance("host-2", "creature-def-2", "p1")
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (ZoneState("battle", (self.gear, self.host1, self.host2), "p1", ZoneKind.BATTLE),),
            "p1",
        )
        self.catalog = CardCatalog((
            CardDefinition("gear-def", (
                CardFaceDefinition("front", "クロスギア", ("クロスギア",)),
            )),
            CardDefinition("creature-def", (
                CardFaceDefinition("front", "クリーチャー1", ("クリーチャー",)),
            )),
            CardDefinition("creature-def-2", (
                CardFaceDefinition("front", "クリーチャー2", ("クリーチャー",)),
            )),
        ))

    def normal(self, **kwargs):
        args = dict(
            card_catalog=self.catalog,
            crossgear_instance_id="gear", host_instance_id="host-1",
            battle_zone_id="battle", action_kind="normal",
            timing_verified=True, normal_cost_payment_checked=True,
            normal_cost_paid=True,
        )
        args.update(kwargs)
        return cross_crossgear(self.state, **args)

    def test_normal_cross_requires_and_accepts_verified_additional_cost(self):
        result = self.normal()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(
            result.game_state.crossgear_attachments,
            (CrossgearAttachment("gear", "host-1"),),
        )
        self.assertTrue(result.game_state.zones[0].cards[0].tapped)

    def test_cross_requires_verified_battle_zone_kind(self):
        wrong = GameState(
            self.state.players,
            (ZoneState("battle", (self.gear, self.host1, self.host2), "p1", ZoneKind.HAND),),
            "p1",
        )
        result = cross_crossgear(
            wrong, card_catalog=self.catalog,
            crossgear_instance_id="gear", host_instance_id="host-1",
            battle_zone_id="battle", action_kind="normal",
            timing_verified=True, normal_cost_payment_checked=True,
            normal_cost_paid=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, wrong)

    def test_unchecked_normal_cost_fails_closed(self):
        result = self.normal(normal_cost_payment_checked=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_unpaid_normal_cost_is_illegal(self):
        result = self.normal(normal_cost_paid=False)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_effect_cross_requires_verified_authorization(self):
        result = cross_crossgear(
            self.state, card_catalog=self.catalog,
            crossgear_instance_id="gear", host_instance_id="host-1",
            battle_zone_id="battle", action_kind="effect",
            timing_verified=True, effect_authorization_checked=True,
            effect_authorized=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)

    def test_unverified_effect_cross_fails_closed(self):
        result = cross_crossgear(
            self.state, card_catalog=self.catalog,
            crossgear_instance_id="gear", host_instance_id="host-1",
            battle_zone_id="battle", action_kind="effect",
            timing_verified=True, effect_authorization_checked=False,
            effect_authorized=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_cannot_cross_to_non_creature(self):
        catalog = CardCatalog(self.catalog.definitions + (
            CardDefinition("spell-def", (
                CardFaceDefinition("front", "呪文", ("呪文",)),
            )),
        ))
        state = GameState(
            self.state.players,
            (ZoneState("battle", (self.gear, CardInstance("spell", "spell-def", "p1")), "p1", ZoneKind.BATTLE),),
            "p1",
        )
        result = cross_crossgear(
            state, card_catalog=catalog,
            crossgear_instance_id="gear", host_instance_id="spell",
            battle_zone_id="battle", action_kind="normal",
            timing_verified=True, normal_cost_payment_checked=True,
            normal_cost_paid=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_re_cross_to_another_creature_moves_attachment(self):
        state = GameState(
            self.state.players, self.state.zones, "p1",
            crossgear_attachments=(CrossgearAttachment("gear", "host-1"),),
        )
        result = cross_crossgear(
            state, card_catalog=self.catalog,
            crossgear_instance_id="gear", host_instance_id="host-2",
            battle_zone_id="battle", action_kind="normal",
            timing_verified=True, normal_cost_payment_checked=True,
            normal_cost_paid=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(
            result.game_state.crossgear_attachments,
            (CrossgearAttachment("gear", "host-2"),),
        )

    def test_cannot_re_cross_to_same_creature(self):
        state = GameState(
            self.state.players, self.state.zones, "p1",
            crossgear_attachments=(CrossgearAttachment("gear", "host-1"),),
        )
        result = cross_crossgear(
            state, card_catalog=self.catalog,
            crossgear_instance_id="gear", host_instance_id="host-1",
            battle_zone_id="battle", action_kind="normal",
            timing_verified=True, normal_cost_payment_checked=True,
            normal_cost_paid=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, state)

    def test_multi_face_crossgear_is_unknown_until_active_face_is_tracked(self):
        catalog = CardCatalog((
            CardDefinition("gear-def", (
                CardFaceDefinition("front", "面1", ("クロスギア",)),
                CardFaceDefinition("back", "面2", ("クロスギア",)),
            )),
            self.catalog.definitions[1],
        ))
        result = cross_crossgear(
            self.state, card_catalog=catalog,
            crossgear_instance_id="gear", host_instance_id="host-1",
            battle_zone_id="battle", action_kind="normal",
            timing_verified=True, normal_cost_payment_checked=True,
            normal_cost_paid=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)


if __name__ == "__main__":
    unittest.main()

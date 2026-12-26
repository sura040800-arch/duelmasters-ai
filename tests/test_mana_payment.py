import unittest

from duelmasters_ai.game import (AuraAttachment, CardComposition, CardInstance, CastleFortification, CrossgearAttachment, GameState, PlayerState, WeaponAttachment, ZoneKind, ZoneState)
from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.mana_payment import ManaSourceFacts, pay_mana_cost


class ManaPaymentTests(unittest.TestCase):
    def make_state(self, specs, mana_kind=ZoneKind.MANA):
        cards = tuple(CardInstance(cid, "def-" + cid, "p1", tapped)
                      for cid, tapped, _ in specs)
        facts = tuple(ManaSourceFacts(cid, civs, tapped)
                      for cid, tapped, civs in specs)
        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (ZoneState("mana-p1", cards, "p1", mana_kind),),
            "p1",
        )
        return state, facts

    def pay(self, specs, required, cost, selected, assigned):
        state, facts = self.make_state(specs)
        return pay_mana_cost(
            state, player_id="p1", mana_zone_id="mana-p1",
            required_civilizations=required, effective_cost=cost,
            sources=facts, selected_card_ids=selected,
            assigned_civilizations=assigned, payment_effects_checked=True,
        ), state


    def test_unverified_mana_zone_identity_fails_closed(self):
        state, facts = self.make_state((("a", False, ("闇",)),), mana_kind=None)
        result = pay_mana_cost(
            state, player_id="p1", mana_zone_id="mana-p1",
            required_civilizations=("闇",), effective_cost=1,
            sources=facts, selected_card_ids=("a",),
            assigned_civilizations=(("a", "闇"),),
            payment_effects_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_non_mana_zone_cannot_be_used_for_payment(self):
        state, facts = self.make_state((("a", False, ("闇",)),), mana_kind=ZoneKind.GRAVEYARD)
        result = pay_mana_cost(
            state, player_id="p1", mana_zone_id="mana-p1",
            required_civilizations=("闇",), effective_cost=1,
            sources=facts, selected_card_ids=("a",),
            assigned_civilizations=(("a", "闇"),),
            payment_effects_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_basic_cost_and_civilization_payment(self):
        specs = (
            ("light", False, ("光",)),
            ("water", False, ("水",)),
            ("fire", False, ("火",)),
            ("nature", False, ("自然",)),
        )
        result, original = self.pay(
            specs, ("光", "水"), 3,
            ("light", "water", "fire"),
            (("light", "光"), ("water", "水"), ("fire", "火")),
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.paid_card_ids, ("fire", "light", "water"))
        mana = result.game_state.zones[0]
        self.assertEqual({c.instance_id for c in mana.cards if c.tapped},
                         {"light", "water", "fire"})
        self.assertEqual(original.zones[0].cards[0].tapped, False)

    def test_payment_preserves_card_faces_and_all_game_state_relations(self):
        mana_card = CardInstance(
            "mana", "def-mana", "p1", False,
            physical_orientation="horizontal", current_face_id="spell-face",
        )
        board_cards = (
            CardInstance("host", "def-host", "p1"),
            CardInstance("aura", "def-aura", "p1"),
            CardInstance("gear", "def-gear", "p1"),
            CardInstance("castle", "def-castle", "p1"),
            CardInstance("shield", "def-shield", "p1"),
            CardInstance("weapon", "def-weapon", "p1"),
        )
        composition = CardComposition(
            "dimension-composition", "dimension", ("mana", "host"),
            effective_face_id="combined-face",
        )
        aura = AuraAttachment("aura", "host", 0)
        crossgear = CrossgearAttachment("gear", "host")
        castle = CastleFortification("castle", "shield")
        weapon = WeaponAttachment("weapon", "host")
        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("mana-p1", (mana_card,), "p1", ZoneKind.MANA),
                ZoneState("battle", board_cards, None, ZoneKind.BATTLE),
            ),
            "p1",
            compositions=(composition,),
            aura_attachments=(aura,),
            crossgear_attachments=(crossgear,),
            castle_fortifications=(castle,),
            weapon_attachments=(weapon,),
        )
        self.assertEqual(state.validate_structure(), ())

        result = pay_mana_cost(
            state,
            player_id="p1",
            mana_zone_id="mana-p1",
            required_civilizations=("光",),
            effective_cost=1,
            sources=(ManaSourceFacts("mana", ("光",), False),),
            selected_card_ids=("mana",),
            assigned_civilizations=(("mana", "光"),),
            payment_effects_checked=True,
        )

        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        updated_mana = result.game_state.zones[0].cards[0]
        self.assertTrue(updated_mana.tapped)
        self.assertEqual(updated_mana.physical_orientation, "horizontal")
        self.assertEqual(updated_mana.current_face_id, "spell-face")
        self.assertEqual(result.game_state.compositions, state.compositions)
        self.assertEqual(result.game_state.aura_attachments, state.aura_attachments)
        self.assertEqual(result.game_state.crossgear_attachments, state.crossgear_attachments)
        self.assertEqual(result.game_state.castle_fortifications, state.castle_fortifications)
        self.assertEqual(result.game_state.weapon_attachments, state.weapon_attachments)
        self.assertEqual(result.game_state.zones[1], state.zones[1])
        self.assertEqual(result.game_state.revision, state.revision + 1)

    def test_one_multicolor_card_cannot_pay_two_civilizations(self):
        specs = (("multi", False, ("光", "水")), ("fire", False, ("火",)))
        result, original = self.pay(
            specs, ("光", "水"), 2, ("multi", "fire"),
            (("multi", "光"), ("fire", "水")),
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, original)

    def test_color_requirements_take_priority_over_reduced_numeric_cost(self):
        specs = (
            ("light", False, ("光",)),
            ("water", False, ("水",)),
            ("fire", False, ("火",)),
        )
        result, _ = self.pay(
            specs, ("光", "水", "火"), 1,
            ("light", "water", "fire"),
            (("light", "光"), ("water", "水"), ("fire", "火")),
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(len(result.paid_card_ids), 3)

    def test_extra_mana_cannot_be_tapped(self):
        specs = tuple((c, False, (civ,)) for c, civ in
                      (("a", "光"), ("b", "水"), ("c", "火"), ("d", "自然")))
        result, original = self.pay(
            specs, ("光",), 2, ("a", "b", "c"),
            (("a", "光"), ("b", "水"), ("c", "火")),
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, original)

    def test_tapped_mana_cannot_be_used(self):
        specs = (("a", True, ("光",)),)
        result, original = self.pay(
            specs, ("光",), 1, ("a",), (("a", "光"),)
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, original)

    def test_missing_required_color_is_illegal(self):
        specs = (("a", False, ("光",)), ("b", False, ("火",)))
        result, original = self.pay(
            specs, ("光", "水"), 2, ("a", "b"),
            (("a", "光"), ("b", "火")),
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, original)

    def test_unverified_effects_fail_closed(self):
        state, facts = self.make_state((("a", False, ("光",)),))
        result = pay_mana_cost(
            state, player_id="p1", mana_zone_id="mana-p1",
            required_civilizations=("光",), effective_cost=1,
            sources=facts, selected_card_ids=("a",),
            assigned_civilizations=(("a", "光"),),
            payment_effects_checked=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)


    def test_boolean_cost_is_unknown_without_state_change(self):
        state, facts = self.make_state((("a", False, ("光",)),))
        result = pay_mana_cost(
            state, player_id="p1", mana_zone_id="mana-p1",
            required_civilizations=("光",), effective_cost=True,
            sources=facts, selected_card_ids=("a",),
            assigned_civilizations=(("a", "光"),),
            payment_effects_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_malformed_source_facts_are_unknown_without_state_change(self):
        state, _ = self.make_state((("a", False, ("光",)),))
        malformed = (ManaSourceFacts("a", ["光"], False),)
        result = pay_mana_cost(
            state, player_id="p1", mana_zone_id="mana-p1",
            required_civilizations=("光",), effective_cost=1,
            sources=malformed, selected_card_ids=("a",),
            assigned_civilizations=(("a", "光"),),
            payment_effects_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_non_boolean_tap_fact_is_unknown_without_state_change(self):
        state, _ = self.make_state((("a", False, ("光",)),))
        malformed = (ManaSourceFacts("a", ("光",), 0),)
        result = pay_mana_cost(
            state, player_id="p1", mana_zone_id="mana-p1",
            required_civilizations=("光",), effective_cost=1,
            sources=malformed, selected_card_ids=("a",),
            assigned_civilizations=(("a", "光"),),
            payment_effects_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_malformed_assignment_is_unknown_without_state_change(self):
        state, facts = self.make_state((("a", False, ("光",)),))
        result = pay_mana_cost(
            state, player_id="p1", mana_zone_id="mana-p1",
            required_civilizations=("光",), effective_cost=1,
            sources=facts, selected_card_ids=("a",),
            assigned_civilizations=(("a",),),
            payment_effects_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)


    def test_invalid_game_state_object_is_unknown_without_exception(self):
        result = pay_mana_cost(
            None, player_id="p1", mana_zone_id="mana-p1",
            required_civilizations=("光",), effective_cost=1,
            sources=(ManaSourceFacts("a", ("光",), False),),
            selected_card_ids=("a",),
            assigned_civilizations=(("a", "光"),),
            payment_effects_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.game_state)


if __name__ == "__main__":
    unittest.main()

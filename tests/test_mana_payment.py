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
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.paid_card_ids, ())
        self.assertEqual(result.game_state, original)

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

        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)
        updated_mana = result.game_state.zones[0].cards[0]
        self.assertFalse(updated_mana.tapped)
        self.assertEqual(updated_mana.physical_orientation, "horizontal")
        self.assertEqual(updated_mana.current_face_id, "spell-face")
        self.assertEqual(result.game_state.compositions, state.compositions)
        self.assertEqual(result.game_state.aura_attachments, state.aura_attachments)
        self.assertEqual(result.game_state.crossgear_attachments, state.crossgear_attachments)
        self.assertEqual(result.game_state.castle_fortifications, state.castle_fortifications)
        self.assertEqual(result.game_state.weapon_attachments, state.weapon_attachments)
        self.assertEqual(result.game_state.zones[1], state.zones[1])
        self.assertEqual(result.game_state.revision, state.revision)

    def test_one_multicolor_card_cannot_pay_two_civilizations(self):
        specs = (("multi", False, ("光", "水")), ("fire", False, ("火",)))
        result, original = self.pay(
            specs, ("光", "水"), 2, ("multi", "fire"),
            (("multi", "光"), ("fire", "水")),
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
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
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.paid_card_ids, ())

    def test_extra_mana_cannot_be_tapped(self):
        specs = tuple((c, False, (civ,)) for c, civ in
                      (("a", "光"), ("b", "水"), ("c", "火"), ("d", "自然")))
        result, original = self.pay(
            specs, ("光",), 2, ("a", "b", "c"),
            (("a", "光"), ("b", "水"), ("c", "火")),
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, original)

    def test_tapped_mana_cannot_be_used(self):
        specs = (("a", True, ("光",)),)
        result, original = self.pay(
            specs, ("光",), 1, ("a",), (("a", "光"),)
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, original)

    def test_missing_required_color_is_illegal(self):
        specs = (("a", False, ("光",)), ("b", False, ("火",)))
        result, original = self.pay(
            specs, ("光", "水"), 2, ("a", "b"),
            (("a", "光"), ("b", "火")),
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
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



class _VerifiedManaPaymentFixtureAdapter:
    """Test-only adapter for the deterministic post-evaluation transition."""
    @staticmethod
    def apply(state, selected_card_ids):
        from duelmasters_ai.rules.mana_payment import _apply_verified_mana_payment_transition
        return _apply_verified_mana_payment_transition(
            state,
            player_id="p1",
            mana_zone_id="mana-p1",
            selected_card_ids=selected_card_ids,
        )


class VerifiedManaPaymentTransitionPrimitiveTests(unittest.TestCase):
    def setUp(self):
        self.first = CardInstance("physical-a", "definition-a", "p1")
        self.second = CardInstance("physical-b", "definition-b", "p1")
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (ZoneState("mana-p1", (self.first, self.second), "p1", ZoneKind.MANA),),
            "p1",
        )

    def test_selected_physical_card_is_tapped_and_identity_is_preserved(self):
        result = _VerifiedManaPaymentFixtureAdapter.apply(
            self.state, ("physical-b",)
        )
        self.assertIs(result.decision.status, DecisionStatus.LEGAL)
        before = {card.instance_id: card for card in self.state.zones[0].cards}
        after = {card.instance_id: card for card in result.game_state.zones[0].cards}
        self.assertEqual(set(after), set(before))
        self.assertIs(after["physical-a"], before["physical-a"])
        self.assertEqual(after["physical-b"].instance_id, before["physical-b"].instance_id)
        self.assertEqual(after["physical-b"].card_definition_id, before["physical-b"].card_definition_id)
        self.assertTrue(after["physical-b"].tapped)
        self.assertFalse(after["physical-a"].tapped)
        self.assertEqual(result.paid_card_ids, ("physical-b",))
        self.assertEqual(result.game_state.revision, self.state.revision + 1)
        self.assertFalse(before["physical-b"].tapped)

    def test_duplicate_or_empty_selection_is_unknown_without_mutation(self):
        for selected in ((), ("physical-a", "physical-a")):
            with self.subTest(selected=selected):
                result = _VerifiedManaPaymentFixtureAdapter.apply(self.state, selected)
                self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(result.game_state, self.state)
                self.assertEqual(result.game_state.revision, self.state.revision)

    def test_missing_physical_card_is_unknown_without_mutation(self):
        result = _VerifiedManaPaymentFixtureAdapter.apply(
            self.state, ("not-in-mana",)
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, self.state)
        self.assertEqual(result.game_state.zones, self.state.zones)

    def test_public_payment_entry_remains_unknown_and_cannot_use_fixture(self):
        result = pay_mana_cost(
            self.state,
            player_id="p1",
            mana_zone_id="mana-p1",
            required_civilizations=("光",),
            effective_cost=1,
            sources=(ManaSourceFacts("physical-b", ("光",), False),),
            selected_card_ids=("physical-b",),
            assigned_civilizations=(("physical-b", "光"),),
            payment_effects_checked=True,
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, self.state)
        self.assertEqual(result.game_state.revision, self.state.revision)
        self.assertFalse(result.game_state.zones[0].cards[1].tapped)


    def test_multiple_selected_physical_cards_are_tapped_and_unselected_cards_are_unchanged(self):
        third = CardInstance("physical-c", "definition-c", "p1")
        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (ZoneState("mana-p1", (self.first, self.second, third), "p1", ZoneKind.MANA),),
            "p1",
        )
        result = _VerifiedManaPaymentFixtureAdapter.apply(
            state, ("physical-a", "physical-c")
        )
        self.assertIs(result.decision.status, DecisionStatus.LEGAL)
        before = {card.instance_id: card for card in state.zones[0].cards}
        after = {card.instance_id: card for card in result.game_state.zones[0].cards}
        self.assertEqual(set(after), set(before))
        self.assertTrue(after["physical-a"].tapped)
        self.assertFalse(after["physical-b"].tapped)
        self.assertTrue(after["physical-c"].tapped)
        for card_id in before:
            self.assertEqual(after[card_id].card_definition_id, before[card_id].card_definition_id)
            self.assertEqual(after[card_id].owner_id, before[card_id].owner_id)
            self.assertEqual(after[card_id].current_face_id, before[card_id].current_face_id)
            self.assertEqual(after[card_id].physical_orientation, before[card_id].physical_orientation)
        self.assertEqual(result.paid_card_ids, ("physical-a", "physical-c"))
        self.assertEqual(result.game_state.revision, state.revision + 1)
        self.assertFalse(self.first.tapped)
        self.assertFalse(self.second.tapped)
        self.assertFalse(third.tapped)


    def test_duplicate_physical_id_in_unrelated_zone_is_rejected_without_mutation(self):
        duplicate = CardInstance("physical-a", "definition-a", "p1")
        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("mana-p1", (self.first, self.second), "p1", ZoneKind.MANA),
                ZoneState("grave-p1", (duplicate,), "p1", ZoneKind.GRAVEYARD),
            ),
            "p1",
        )
        result = _VerifiedManaPaymentFixtureAdapter.apply(
            state, ("physical-b",)
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, state)
        self.assertEqual(result.game_state.revision, state.revision)
        self.assertEqual(result.game_state.zones, state.zones)
        self.assertFalse(self.first.tapped)
        self.assertFalse(self.second.tapped)


if __name__ == "__main__":
    unittest.main()

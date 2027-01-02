import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState, TurnCursor, TurnStep
from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.mana_payment import (
    ManaSourceFacts,
    _apply_verified_mana_payment_transition,
    pay_mana_cost,
)
from duelmasters_ai.rules.main_step_payment import execute_main_step_payment


class MainStepPaymentTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("hand", (CardInstance("spell", "spell-def", "p1"),), "p1"),
                ZoneState("mana", (
                    CardInstance("m-light", "m1", "p1"),
                    CardInstance("m-water", "m2", "p1"),
                    CardInstance("m-fire", "m3", "p1"),
                ), "p1", ZoneKind.MANA),
            ), "p1",
        )
        self.turn = TurnCursor(3, "p1", TurnStep.MAIN)
        self.sources = (
            ManaSourceFacts("m-light", ("光",), False),
            ManaSourceFacts("m-water", ("水",), False),
            ManaSourceFacts("m-fire", ("火",), False),
        )
        self.args = dict(
            player_id="p1", card_instance_id="spell", source_zone_id="hand",
            mana_zone_id="mana", prohibited=False, alternative_cost_payable=True,
            cost_effects_checked=True, required_civilizations=("光", "水"),
            effective_cost=3, cost_modifiers_checked=True, sources=self.sources,
            selected_mana_card_ids=("m-light", "m-water", "m-fire"),
            assigned_civilizations=(("m-light", "光"), ("m-water", "水"), ("m-fire", "火")),
            payment_effects_checked=True,
        )

    def assert_unchanged(self, result):
        self.assertIs(result.game_state, self.state)
        self.assertEqual(result.game_state.revision, self.state.revision)
        self.assertEqual(result.game_state.zones, self.state.zones)

    def test_untrusted_caller_flags_cannot_authorize_payment(self):
        result = execute_main_step_payment(self.state, self.turn, **self.args)
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIn("総合ゲームルール Ver.1.55", result.decision.rule_reference)
        self.assertNotIn("Ver.1.54", result.decision.rule_reference)
        self.assert_unchanged(result)

    def test_wrong_step_is_illegal_without_payment(self):
        result = execute_main_step_payment(
            self.state, TurnCursor(3, "p1", TurnStep.DRAW), **self.args)
        self.assertIs(result.decision.status, DecisionStatus.ILLEGAL)
        self.assert_unchanged(result)

    def test_unverified_cost_effects_do_not_pay(self):
        result = execute_main_step_payment(
            self.state, self.turn, **dict(self.args, cost_effects_checked=False))
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assert_unchanged(result)

    def test_insufficient_mana_claim_is_unknown_before_trusted_cost_evaluation(self):
        result = execute_main_step_payment(
            self.state, self.turn,
            **dict(self.args, selected_mana_card_ids=("m-light", "m-water"),
                   assigned_civilizations=(("m-light", "光"), ("m-water", "水"))))
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assert_unchanged(result)

    def test_card_must_exist_in_hand(self):
        result = execute_main_step_payment(
            self.state, self.turn, **dict(self.args, card_instance_id="missing"))
        self.assertIs(result.decision.status, DecisionStatus.ILLEGAL)
        self.assert_unchanged(result)

    def test_non_active_player_mismatch_is_unknown(self):
        result = execute_main_step_payment(
            self.state, self.turn, **dict(self.args, player_id="p2"))
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assert_unchanged(result)



    def test_public_payment_entry_rejects_caller_facts_without_mutation(self):
        result = pay_mana_cost(
            self.state,
            player_id="p1",
            mana_zone_id="mana",
            required_civilizations=("光", "水"),
            effective_cost=3,
            sources=self.sources,
            selected_card_ids=("m-light", "m-water", "m-fire"),
            assigned_civilizations=(
                ("m-light", "光"), ("m-water", "水"), ("m-fire", "火")
            ),
            payment_effects_checked=True,
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, self.state)
        self.assertEqual(result.game_state.revision, self.state.revision)
        self.assertEqual(result.game_state.zones, self.state.zones)

    # Test-local adapter: these fixture-selected IDs exercise only the final
    # immutable transition. They are not passed to any production entry point
    # and do not establish cost, civilization, timing, or payment legality.
    def test_fixture_adapter_applies_exact_physical_mana_taps(self):
        result = _apply_verified_mana_payment_transition(
            self.state,
            player_id="p1",
            mana_zone_id="mana",
            selected_card_ids=("m-light", "m-water"),
        )
        self.assertIs(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.revision, self.state.revision + 1)
        before = {card.instance_id: card for card in self.state.zones[1].cards}
        after = {card.instance_id: card for card in result.game_state.zones[1].cards}
        self.assertEqual(set(before), set(after))
        for card_id in before:
            self.assertIs(after[card_id].card_definition_id, before[card_id].card_definition_id)
            self.assertEqual(after[card_id].tapped, card_id in {"m-light", "m-water"})
        self.assertEqual(result.paid_card_ids, ("m-light", "m-water"))
        self.assertFalse(self.state.zones[1].cards[0].tapped)

    def test_fixture_adapter_preserves_unrelated_zone_and_physical_identity(self):
        unrelated = CardInstance("other", "other-def", "p2")
        state = GameState(
            self.state.players,
            self.state.zones + (
                ZoneState("graveyard-p2", (unrelated,), "p2", ZoneKind.GRAVEYARD),
            ),
            self.state.active_player_id,
            revision=self.state.revision,
        )
        result = _apply_verified_mana_payment_transition(
            state,
            player_id="p1",
            mana_zone_id="mana",
            selected_card_ids=("m-light", "m-water"),
        )
        self.assertIs(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.revision, state.revision + 1)
        before = {
            card.instance_id: card
            for zone in state.zones
            for card in zone.cards
        }
        after = {
            card.instance_id: card
            for zone in result.game_state.zones
            for card in zone.cards
        }
        self.assertEqual(set(before), set(after))
        for card_id, original in before.items():
            moved = after[card_id]
            self.assertEqual(
                (moved.instance_id, moved.card_definition_id, moved.owner_id),
                (original.instance_id, original.card_definition_id, original.owner_id),
            )
            self.assertEqual(
                moved.tapped,
                True if card_id in ("m-light", "m-water") else original.tapped,
            )
        self.assertEqual(result.game_state.zones[2], state.zones[2])
        self.assertEqual(result.paid_card_ids, ("m-light", "m-water"))

    def test_fixture_adapter_rejects_missing_card_without_mutation(self):
        result = _apply_verified_mana_payment_transition(
            self.state,
            player_id="p1",
            mana_zone_id="mana",
            selected_card_ids=("m-light", "missing"),
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, self.state)
        self.assertEqual(result.game_state.revision, self.state.revision)
        self.assertEqual(result.game_state.zones, self.state.zones)

    def test_fixture_adapter_rejects_duplicate_physical_card_without_mutation(self):
        result = _apply_verified_mana_payment_transition(
            self.state,
            player_id="p1",
            mana_zone_id="mana",
            selected_card_ids=("m-light", "m-light"),
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, self.state)
        self.assertEqual(result.game_state.revision, self.state.revision)
        self.assertEqual(result.game_state.zones, self.state.zones)

    def test_fixture_adapter_rejects_tapped_card_without_mutation(self):
        tapped_state = GameState(
            self.state.players,
            (
                self.state.zones[0],
                ZoneState(
                    "mana",
                    (CardInstance("m-light", "m1", "p1", tapped=True),
                     CardInstance("m-water", "m2", "p1"),
                     CardInstance("m-fire", "m3", "p1")),
                    "p1", ZoneKind.MANA,
                ),
            ),
            "p1",
            revision=self.state.revision,
        )
        result = _apply_verified_mana_payment_transition(
            tapped_state,
            player_id="p1",
            mana_zone_id="mana",
            selected_card_ids=("m-light",),
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, tapped_state)
        self.assertEqual(result.game_state.revision, tapped_state.revision)
        self.assertEqual(result.game_state.zones, tapped_state.zones)


if __name__ == "__main__":
    unittest.main()

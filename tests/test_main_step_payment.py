import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState, TurnCursor, TurnStep
from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.mana_payment import ManaSourceFacts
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

    def test_declares_and_pays_without_moving_card_out_of_hand(self):
        result = execute_main_step_payment(self.state, self.turn, **self.args)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertIn("総合ゲームルール Ver.1.55", result.decision.source)
        self.assertIn("601.1a-601.1g", result.decision.source)
        self.assertEqual(result.execution.stage.value, "mana_paid")
        self.assertEqual(result.paid_card_ids, ("m-fire", "m-light", "m-water"))
        self.assertEqual(result.game_state.zones[0].cards[0].instance_id, "spell")
        self.assertEqual(sum(c.tapped for c in result.game_state.zones[1].cards), 3)
        self.assertEqual(sum(c.tapped for c in self.state.zones[1].cards), 0)

    def test_wrong_step_does_not_pay(self):
        result = execute_main_step_payment(
            self.state, TurnCursor(3, "p1", TurnStep.DRAW), **self.args)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_unverified_cost_effects_do_not_pay(self):
        result = execute_main_step_payment(
            self.state, self.turn, **dict(self.args, cost_effects_checked=False))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_insufficient_mana_does_not_mutate(self):
        result = execute_main_step_payment(
            self.state, self.turn,
            **dict(self.args, selected_mana_card_ids=("m-light", "m-water"),
                   assigned_civilizations=(("m-light", "光"), ("m-water", "水"))))
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_card_must_exist_in_hand(self):
        result = execute_main_step_payment(
            self.state, self.turn,
            **dict(self.args, card_instance_id="missing"))
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_non_active_player_cannot_execute(self):
        result = execute_main_step_payment(
            self.state, self.turn, **dict(self.args, player_id="p2"))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)


if __name__ == "__main__":
    unittest.main()

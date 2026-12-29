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

    def assert_unchanged(self, result):
        self.assertIs(result.game_state, self.state)
        self.assertEqual(result.game_state.revision, self.state.revision)
        self.assertEqual(result.game_state.zones, self.state.zones)

    def test_untrusted_caller_flags_cannot_authorize_payment(self):
        result = execute_main_step_payment(self.state, self.turn, **self.args)
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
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


if __name__ == "__main__":
    unittest.main()

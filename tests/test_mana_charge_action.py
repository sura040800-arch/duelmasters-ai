import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState, TurnCursor, TurnStep
from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.mana_charge_action import execute_mana_charge_action


class ManaChargeActionIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("hand-p1", (CardInstance("c1", "def1", "p1"),), "p1", ZoneKind.HAND),
                ZoneState("mana-p1", (), "p1", ZoneKind.MANA),
            ),
            "p1",
        )
        self.turn = TurnCursor(1, "p1", TurnStep.MANA_CHARGE)
        self.args = dict(
            player_id="p1", hand_zone_id="hand-p1", mana_zone_id="mana-p1",
            card_instance_id="c1", charges_made=0, allowed_charges=1,
            civilization_count=1, card_civilizations_checked=True, placement_effects_checked=True,
        )

    def test_charge_is_integrated_with_turn_step_and_state(self):
        result = execute_mana_charge_action(self.state, self.turn, **self.args)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.charges_made, 1)
        self.assertEqual(result.game_state.revision, 1)
        self.assertEqual(result.game_state.zones[0].cards, ())
        self.assertEqual(len(result.game_state.zones[1].cards), 1)

    def test_wrong_step_does_not_mutate(self):
        wrong_turn = TurnCursor(1, "p1", TurnStep.MAIN)
        result = execute_mana_charge_action(self.state, wrong_turn, **self.args)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)
        self.assertEqual(result.charges_made, 0)

    def test_non_active_player_cannot_charge(self):
        args = dict(self.args, player_id="p2", hand_zone_id="hand-p1", mana_zone_id="mana-p1")
        result = execute_mana_charge_action(self.state, self.turn, **args)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_cursor_state_mismatch_fails_closed(self):
        wrong_turn = TurnCursor(1, "p2", TurnStep.MANA_CHARGE)
        result = execute_mana_charge_action(self.state, wrong_turn, **self.args)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_unverified_civilizations_do_not_execute(self):
        args = dict(self.args, card_civilizations_checked=False)
        result = execute_mana_charge_action(self.state, self.turn, **args)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_multicolor_card_enters_tapped_from_verified_count(self):
        args = dict(self.args, civilization_count=2)
        result = execute_mana_charge_action(self.state, self.turn, **args)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertTrue(result.game_state.zones[1].cards[0].tapped)

    def test_unknown_placement_effects_do_not_execute(self):
        args = dict(self.args, placement_effects_checked=False)
        result = execute_mana_charge_action(self.state, self.turn, **args)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)
        self.assertEqual(result.charges_made, 0)


if __name__ == "__main__":
    unittest.main()

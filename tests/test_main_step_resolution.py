import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.card_execution import (
    declare_card_execution, mark_civilizations_paid, determine_execution_cost,
    mark_execution_mana_paid,
)
from duelmasters_ai.rules.main_step_resolution import resolve_paid_main_step_card


class MainStepResolutionTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("hand", (CardInstance("card", "def", "p1"),), "p1", kind=ZoneKind.HAND),
                ZoneState("battle", (), None, kind=ZoneKind.BATTLE),
                ZoneState("grave", (), "p1", kind=ZoneKind.GRAVEYARD),
            ), "p1",
        )
        e = declare_card_execution(
            player_id="p1", card_instance_id="card", source_zone_id="hand",
            prohibited=False, alternative_cost_payable=True, cost_effects_checked=True,
        ).execution
        e = mark_civilizations_paid(e, payment_verified=True).execution
        e = determine_execution_cost(e, effective_cost=2, modifiers_checked=True).execution
        self.execution = mark_execution_mana_paid(e, payment_verified=True).execution
        self.args = dict(
            card_kind="creature", card_kind_checked=True,
            required_actions_checked=True, required_actions_done=True,
            summon_completed=True, spell_text_processed_in_order=False,
            battle_zone_id="battle", graveyard_zone_id="grave",
            replacement_effects_checked=True, movement_authorization_checked=True,
            movement_authorized=True, creature_enters_tapped=False,
        )

    def test_creature_moves_to_battle_after_verified_summon(self):
        result = resolve_paid_main_step_card(self.state, self.execution, **self.args)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.zones[0].cards, ())
        self.assertEqual(result.game_state.zones[1].cards[0].instance_id, "card")
        self.assertEqual(result.execution.stage.value, "executed")

    def test_spell_moves_to_grave_after_ordered_text_processing(self):
        args = dict(self.args, card_kind="spell", summon_completed=False,
                    spell_text_processed_in_order=True)
        result = resolve_paid_main_step_card(self.state, self.execution, **args)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.zones[2].cards[0].instance_id, "card")

    def test_unprocessed_spell_does_not_move(self):
        args = dict(self.args, card_kind="spell", summon_completed=False,
                    spell_text_processed_in_order=False)
        result = resolve_paid_main_step_card(self.state, self.execution, **args)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_unverified_replacement_effect_does_not_move(self):
        result = resolve_paid_main_step_card(
            self.state, self.execution,
            **dict(self.args, replacement_effects_checked=False))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_unpaid_card_does_not_move(self):
        result = resolve_paid_main_step_card(
            self.state, self.execution,
            **dict(self.args, required_actions_checked=False))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_unknown_card_kind_does_not_move(self):
        result = resolve_paid_main_step_card(
            self.state, self.execution,
            **dict(self.args, card_kind_checked=False))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)


if __name__ == "__main__":
    unittest.main()

import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.card_execution import CardExecution, ExecutionStage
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
        # A manually constructed record is a negative-test fixture only. It
        # does not represent trusted evidence or authorize production play.
        self.execution = CardExecution(
            player_id="p1", card_instance_id="card", source_zone_id="hand",
            stage=ExecutionStage.MANA_PAID,
        )
        self.args = dict(
            card_kind="creature", card_kind_checked=True,
            required_actions_checked=True, required_actions_done=True,
            summon_completed=True, spell_text_processed_in_order=False,
            battle_zone_id="battle", graveyard_zone_id="grave",
            replacement_effects_checked=True, movement_authorization_checked=True,
            movement_authorized=True, creature_enters_tapped=False,
        )

    def assert_unchanged(self, result):
        self.assertIs(result.game_state, self.state)
        self.assertEqual(result.game_state.revision, self.state.revision)
        self.assertEqual(result.game_state.zones, self.state.zones)

    def test_caller_claimed_creature_summon_cannot_move_card(self):
        result = resolve_paid_main_step_card(self.state, self.execution, **self.args)
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assert_unchanged(result)

    def test_caller_claimed_spell_resolution_cannot_move_card(self):
        args = dict(self.args, card_kind="spell", summon_completed=False,
                    spell_text_processed_in_order=True)
        result = resolve_paid_main_step_card(self.state, self.execution, **args)
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assert_unchanged(result)

    def test_unprocessed_spell_is_unknown_without_trusted_execution(self):
        args = dict(self.args, card_kind="spell", summon_completed=False,
                    spell_text_processed_in_order=False)
        result = resolve_paid_main_step_card(self.state, self.execution, **args)
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assert_unchanged(result)

    def test_unverified_replacement_effect_does_not_move(self):
        result = resolve_paid_main_step_card(
            self.state, self.execution,
            **dict(self.args, replacement_effects_checked=False))
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assert_unchanged(result)

    def test_unpaid_or_untrusted_execution_does_not_move(self):
        result = resolve_paid_main_step_card(
            self.state, self.execution,
            **dict(self.args, required_actions_checked=False))
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assert_unchanged(result)

    def test_unknown_card_kind_does_not_move(self):
        result = resolve_paid_main_step_card(
            self.state, self.execution,
            **dict(self.args, card_kind_checked=False))
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assert_unchanged(result)


if __name__ == "__main__":
    unittest.main()

import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneState, TurnCursor, TurnStep
from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.turn_start import UntapCardFacts
from duelmasters_ai.rules.turn_start_action import execute_turn_start_untap


class TurnStartUntapActionTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("battle-p1", (
                    CardInstance("creature", "d1", "p1", True),
                    CardInstance("silent", "d2", "p1", True),
                ), "p1"),
                ZoneState("mana-p1", (CardInstance("mana", "d3", "p1", True),), "p1"),
                ZoneState("battle-p2", (CardInstance("enemy", "d4", "p2", True),), "p2"),
            ),
            "p1",
        )
        self.turn = TurnCursor(2, "p1", TurnStep.TURN_START)
        self.cards = (
            UntapCardFacts("creature", "p1", "battle", True),
            UntapCardFacts("silent", "p1", "battle", True, has_silent_skill=True),
            UntapCardFacts("mana", "p1", "mana", True),
        )
        self.args = dict(
            turn_player_id="p1", cards=self.cards,
            selected_untap_card_ids=("creature", "mana"),
            complete_snapshot_and_effect_checks_verified=True,
        )

    def test_applies_simultaneous_untap_and_reports_silent_skill(self):
        result = execute_turn_start_untap(self.state, self.turn, **self.args)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.untapped_card_ids, ("creature", "mana"))
        self.assertEqual(result.silent_skill_pending_card_ids, ("silent",))
        battle = result.game_state.zones[0]
        mana = result.game_state.zones[1]
        enemy = result.game_state.zones[2]
        self.assertFalse(battle.cards[0].tapped)
        self.assertTrue(battle.cards[1].tapped)
        self.assertFalse(mana.cards[0].tapped)
        self.assertTrue(enemy.cards[0].tapped)
        self.assertTrue(self.state.zones[0].cards[0].tapped)

    def test_wrong_step_does_not_mutate(self):
        result = execute_turn_start_untap(
            self.state, TurnCursor(2, "p1", TurnStep.DRAW), **self.args)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_unverified_snapshot_does_not_mutate(self):
        args = dict(self.args, complete_snapshot_and_effect_checks_verified=False)
        result = execute_turn_start_untap(self.state, self.turn, **args)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_mismatched_card_state_fails_closed(self):
        wrong = tuple(
            UntapCardFacts("creature", "p1", "battle", False)
            if x.card_id == "creature" else x for x in self.cards)
        result = execute_turn_start_untap(
            self.state, self.turn, **dict(self.args, cards=wrong))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_enemy_card_cannot_be_untapped(self):
        facts = self.cards + (UntapCardFacts("enemy", "p2", "battle", True),)
        result = execute_turn_start_untap(
            self.state, self.turn, **dict(self.args, cards=facts))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)


if __name__ == "__main__":
    unittest.main()

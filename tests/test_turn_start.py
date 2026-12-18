import unittest

from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.turn_start import UntapCardFacts, evaluate_turn_start_untap


class TurnStartUntapTests(unittest.TestCase):
    def setUp(self):
        self.cards = (
            UntapCardFacts("creature", "p1", "battle", True),
            UntapCardFacts("mana", "p1", "mana", True),
            UntapCardFacts("silent", "p1", "battle", True, has_silent_skill=True),
            UntapCardFacts("already-up", "p1", "battle", False),
            UntapCardFacts("prevented", "p1", "mana", True, untap_prevented=True),
            UntapCardFacts("field", "p1", "battle", True, is_field=True, field_is_inverted=True),
        )

    def test_simultaneous_untap_selection_and_silent_skill_pending(self):
        result = evaluate_turn_start_untap(
            turn_player_id="p1",
            cards=self.cards,
            selected_untap_card_ids=("creature", "mana"),
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.untap_card_ids, ("creature", "mana"))
        self.assertEqual(result.silent_skill_trigger_card_ids, ("silent",))

    def test_silent_skill_can_be_declined_from_untapping(self):
        result = evaluate_turn_start_untap(
            turn_player_id="p1",
            cards=self.cards,
            selected_untap_card_ids=("creature", "mana"),
            silent_skill_declined_card_ids=("silent",),
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.silent_skill_trigger_card_ids, ("silent",))

    def test_cannot_untap_prevented_card(self):
        result = evaluate_turn_start_untap(
            turn_player_id="p1", cards=self.cards,
            selected_untap_card_ids=("prevented",),
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_cannot_untap_inverted_field(self):
        result = evaluate_turn_start_untap(
            turn_player_id="p1", cards=self.cards,
            selected_untap_card_ids=("field",),
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_cannot_untap_already_untapped_card(self):
        result = evaluate_turn_start_untap(
            turn_player_id="p1", cards=self.cards,
            selected_untap_card_ids=("already-up",),
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_silent_skill_must_be_a_valid_tapped_creature(self):
        result = evaluate_turn_start_untap(
            turn_player_id="p1", cards=self.cards,
            selected_untap_card_ids=(),
            silent_skill_declined_card_ids=("creature",),
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_duplicate_card_ids_fail_closed(self):
        duplicate = self.cards + (self.cards[0],)
        result = evaluate_turn_start_untap(
            turn_player_id="p1", cards=duplicate, selected_untap_card_ids=(),
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)


if __name__ == "__main__":
    unittest.main()

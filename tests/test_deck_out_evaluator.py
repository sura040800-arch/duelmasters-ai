import unittest
from dataclasses import replace

from duelmasters_ai.game.state import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules.deck_out_evaluator import (
    EVALUATOR_ID,
    evaluate_deck_out,
    evaluate_deck_out_after_transition,
)
from duelmasters_ai.rules.evidence import EvidenceIssuer
from duelmasters_ai.rules.status import DecisionStatus


def state_with_decks(p1_cards=(), p2_cards=(), *, p1_owner="p1", p2_owner="p2"):
    return GameState(
        players=(PlayerState("p1"), PlayerState("p2")),
        zones=(
            ZoneState("deck-p1", tuple(p1_cards), p1_owner, ZoneKind.DECK),
            ZoneState("deck-p2", tuple(p2_cards), p2_owner, ZoneKind.DECK),
        ),
        active_player_id="p1",
        revision=9,
        game_id="game-deck-out-1",
    )


def card(instance_id, owner):
    return CardInstance(instance_id, f"definition-{instance_id}", owner)


class BrokenValidationGameState(GameState):
    def validate_structure(self):
        raise RuntimeError("malformed nested state")


class ForgedValidationGameState(GameState):
    def validate_structure(self):
        # A caller-controlled subclass could claim arbitrary malformed state is valid.
        return ()


class PlayerIdString(str):
    pass


class GameIdString(str):
    pass


class ForgedEmptyDeckZone(ZoneState):
    def __getattribute__(self, name):
        if name == "cards":
            return ()
        return super().__getattribute__(name)


class DeckOutEvaluatorTests(unittest.TestCase):
    def test_structural_validation_exception_returns_unknown_without_receipt(self):
        valid = state_with_decks((card("p1-card", "p1"),), ())
        state = BrokenValidationGameState(**valid.__dict__)
        before = state.__dict__.copy()
        receipt, decision = evaluate_deck_out(state, EvidenceIssuer())
        self.assertIsNone(receipt)
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(state.__dict__, before)

    def test_subclass_cannot_override_validation_to_authorize_deck_out(self):
        valid = state_with_decks((card("p1-card", "p1"),), ())
        state = ForgedValidationGameState(**valid.__dict__)
        issuer = EvidenceIssuer()
        before = state.__dict__.copy()

        receipt, decision = evaluate_deck_out(state, issuer)

        self.assertIsNone(receipt)
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(state.__dict__, before)

    def test_exactly_one_empty_opponent_deck_issues_and_consumes_game_outcome(self):
        state = state_with_decks((card("p1-card", "p1"),), ())
        issuer = EvidenceIssuer()
        before = state

        receipt, decision = evaluate_deck_out(state, issuer)

        self.assertIs(decision.status, DecisionStatus.LEGAL)
        self.assertIsNotNone(receipt)
        self.assertEqual(receipt.evaluator_id, EVALUATOR_ID)
        self.assertEqual(receipt.binding.player_id, "p1")
        self.assertEqual(receipt.binding.game_loser_id, "p2")
        self.assertIsNone(receipt.binding.card_instance_id)
        self.assertEqual(receipt.binding.source_zone_id, "deck-p2")
        self.assertEqual(receipt.binding.rule_clauses, ("104.2b",))
        self.assertEqual(state, before)
        self.assertIs(issuer.consume(receipt, receipt.binding).status, DecisionStatus.LEGAL)
        self.assertIs(issuer.consume(receipt, receipt.binding).status, DecisionStatus.UNKNOWN)

    def test_winner_selection_is_deterministic_and_independent_of_player_tuple_order(self):
        base = state_with_decks((card("p1-card", "p1"),), ())
        reversed_players = replace(
            base,
            players=(PlayerState("p2"), PlayerState("p1")),
            active_player_id="p2",
        )
        receipt, decision = evaluate_deck_out(reversed_players, EvidenceIssuer())
        self.assertIs(decision.status, DecisionStatus.LEGAL)
        self.assertIsNotNone(receipt)
        self.assertEqual(receipt.binding.game_loser_id, "p2")
        self.assertEqual(receipt.binding.player_id, "p1")

    def test_string_subclass_player_id_returns_unknown_without_exception_or_mutation(self):
        valid = state_with_decks((card("p1-card", "p1"),), ())
        state = replace(
            valid,
            players=(PlayerState(PlayerIdString("p1")), PlayerState("p2")),
        )
        issuer = EvidenceIssuer()
        before = state

        receipt, decision = evaluate_deck_out(state, issuer)

        self.assertIsNone(receipt)
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(state, before)

    def test_string_subclass_game_id_returns_unknown_without_exception_or_mutation(self):
        valid = state_with_decks((card("p1-card", "p1"),), ())
        state = replace(valid, game_id=GameIdString("game-deck-out-1"))
        issuer = EvidenceIssuer()
        before = state

        receipt, decision = evaluate_deck_out(state, issuer)

        self.assertIsNone(receipt)
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(state, before)

    def test_zone_subclass_cannot_spoof_an_empty_deck(self):
        valid = state_with_decks((card("p1-card", "p1"),), (card("p2-card", "p2"),))
        genuine_deck = valid.zones[1]
        forged = ForgedEmptyDeckZone(
            genuine_deck.zone_id,
            genuine_deck.cards,
            genuine_deck.owner_id,
            genuine_deck.kind,
        )
        state = replace(valid, zones=(valid.zones[0], forged))
        issuer = EvidenceIssuer()

        receipt, decision = evaluate_deck_out(state, issuer)

        self.assertIsNone(receipt)
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(valid.zones[1].cards, (card("p2-card", "p2"),))
        self.assertEqual(state.zones[1].__dict__["cards"], (card("p2-card", "p2"),))

    def test_no_empty_deck_returns_unknown_without_receipt(self):
        state = state_with_decks((card("p1-card", "p1"),), (card("p2-card", "p2"),))
        receipt, decision = evaluate_deck_out(state, EvidenceIssuer())
        self.assertIsNone(receipt)
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)

    def test_both_empty_decks_are_ambiguous_and_fail_closed(self):
        receipt, decision = evaluate_deck_out(state_with_decks(), EvidenceIssuer())
        self.assertIsNone(receipt)
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)

    def test_missing_deck_zone_returns_unknown(self):
        state = replace(state_with_decks(), zones=(ZoneState("deck-p1", (), "p1", ZoneKind.DECK),))
        receipt, decision = evaluate_deck_out(state, EvidenceIssuer())
        self.assertIsNone(receipt)
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)

    def test_unverified_or_duplicate_deck_owner_returns_unknown(self):
        state = state_with_decks(p1_owner="p1", p2_owner="p1")
        receipt, decision = evaluate_deck_out(state, EvidenceIssuer())
        self.assertIsNone(receipt)
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)

    def test_stale_revision_binding_is_rejected(self):
        state = state_with_decks((card("p1-card", "p1"),), ())
        issuer = EvidenceIssuer()
        receipt, decision = evaluate_deck_out(state, issuer)
        self.assertIs(decision.status, DecisionStatus.LEGAL)
        stale = replace(receipt.binding, state_revision=state.revision + 1)
        self.assertIs(issuer.consume(receipt, stale).status, DecisionStatus.UNKNOWN)

    def test_non_game_state_is_unknown(self):
        receipt, decision = evaluate_deck_out(object(), EvidenceIssuer())
        self.assertIsNone(receipt)
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)

    def test_invalid_revision_returns_unknown_without_raising_or_mutating(self):
        valid = state_with_decks((card("p1-card", "p1"),), ())
        for revision in (True, -1, "9"):
            with self.subTest(revision=revision):
                state = replace(valid, revision=revision)
                before = state
                receipt, decision = evaluate_deck_out(state, EvidenceIssuer())
                self.assertIsNone(receipt)
                self.assertIs(decision.status, DecisionStatus.UNKNOWN)
                self.assertEqual(state, before)

    def test_transition_hook_issues_deck_out_receipt_after_intermediate_deck_emptying(self):
        before = state_with_decks(
            (card("p1-card", "p1"),),
            (card("p2-card", "p2"),),
        )
        after = replace(
            before,
            zones=(before.zones[0], replace(before.zones[1], cards=())),
            revision=before.revision + 1,
        )
        issuer = EvidenceIssuer()

        receipt, decision = evaluate_deck_out_after_transition(before, after, issuer)

        self.assertIs(decision.status, DecisionStatus.LEGAL)
        self.assertIsNotNone(receipt)
        self.assertEqual(receipt.binding.game_id, before.game_id)
        self.assertEqual(receipt.binding.state_revision, after.revision)
        self.assertEqual(receipt.binding.game_loser_id, "p2")
        self.assertEqual(after.zones[1].cards, ())
        self.assertIs(issuer.consume(receipt, receipt.binding).status, DecisionStatus.LEGAL)
        self.assertIs(issuer.consume(receipt, receipt.binding).status, DecisionStatus.UNKNOWN)

    def test_transition_hook_rejects_cross_game_or_nonadvancing_revision(self):
        before = state_with_decks((card("p1-card", "p1"),), (card("p2-card", "p2"),))
        issuer = EvidenceIssuer()
        invalid_states = (
            replace(before, game_id="different-game", revision=before.revision + 1),
            replace(before, revision=before.revision),
            replace(before, revision=before.revision + 2),
        )
        for after in invalid_states:
            with self.subTest(game_id=after.game_id, revision=after.revision):
                receipt, decision = evaluate_deck_out_after_transition(before, after, issuer)
                self.assertIsNone(receipt)
                self.assertIs(decision.status, DecisionStatus.UNKNOWN)
                self.assertEqual(after.zones[1].cards, (card("p2-card", "p2"),))


if __name__ == "__main__":
    unittest.main()

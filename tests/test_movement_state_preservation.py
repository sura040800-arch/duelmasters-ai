import unittest

from duelmasters_ai.game import (
    AuraAttachment,
    CardComposition,
    CardInstance,
    GameState,
    PlayerState,
    TurnCursor,
    TurnStep,
    ZoneKind,
    ZoneState,
)
from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.draw_action import execute_normal_draw
from duelmasters_ai.rules.mana_charge import perform_mana_charge


def state_with_extended_relationships(*, hand_card: CardInstance, deck_card: CardInstance):
    host = CardInstance("host", "host-definition", "p1")
    aura = CardInstance("aura", "aura-definition", "p1")
    component = CardInstance("component", "component-definition", "p1")
    return GameState(
        players=(PlayerState("p1"), PlayerState("p2")),
        zones=(
            ZoneState("hand", (hand_card,), "p1", ZoneKind.HAND),
            ZoneState("mana", (), "p1", ZoneKind.MANA),
            ZoneState("deck", (deck_card,), "p1", ZoneKind.DECK),
            ZoneState("battle", (host, aura, component), "p1", ZoneKind.BATTLE),
        ),
        active_player_id="p1",
        compositions=(
            CardComposition("existing-composition", "verified-test-fixture",
                            ("host", "component")),
        ),
        aura_attachments=(AuraAttachment("aura", "host", 0),),
    )


class MovementStatePreservationTests(unittest.TestCase):
    def setUp(self):
        self.hand_card = CardInstance(
            "hand-card", "hand-definition", "p1",
            physical_orientation="horizontal", current_face_id="spell-face",
        )
        self.deck_card = CardInstance(
            "deck-card", "deck-definition", "p1",
            physical_orientation="inverted", current_face_id="lower-face",
        )
        self.state = state_with_extended_relationships(
            hand_card=self.hand_card, deck_card=self.deck_card
        )

    def test_mana_charge_preserves_unrelated_compositions_attachments_and_card_face(self):
        result = perform_mana_charge(
            self.state,
            player_id="p1",
            hand_zone_id="hand",
            mana_zone_id="mana",
            card_instance_id="hand-card",
            charges_already_made=0,
            allowed_charges_this_step=1,
            is_multicolor_card=False,
            placement_effects_checked=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.compositions, self.state.compositions)
        self.assertEqual(result.game_state.aura_attachments, self.state.aura_attachments)
        moved = next(card for zone in result.game_state.zones
                     for card in zone.cards if card.instance_id == "hand-card")
        self.assertEqual(moved.physical_orientation, "inverted")
        self.assertEqual(moved.current_face_id, "spell-face")

    def test_draw_preserves_unrelated_compositions_attachments_and_card_face(self):
        result = execute_normal_draw(
            self.state,
            TurnCursor(2, "p1", TurnStep.DRAW),
            player_id="p1",
            deck_zone_id="deck",
            hand_zone_id="hand",
            top_card_instance_id="deck-card",
            is_first_player=False,
            is_first_turn=False,
            replacement_and_prevention_checked=True,
            draw_triggers_checked_and_resolved=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.game_state, self.state)
        self.assertEqual(result.game_state.compositions, self.state.compositions)
        self.assertEqual(result.game_state.aura_attachments, self.state.aura_attachments)
        self.assertEqual(self.state.zones[2].cards, (self.deck_card,))
        self.assertEqual(self.state.zones[0].cards, (self.hand_card,))
        self.assertEqual(self.state.revision, 0)
        self.assertEqual(self.deck_card.physical_orientation, "inverted")
        self.assertEqual(self.deck_card.current_face_id, "lower-face")


if __name__ == "__main__":
    unittest.main()

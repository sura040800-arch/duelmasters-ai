import unittest

from duelmasters_ai.game import (
    CardCatalog, CardDefinition, CardFaceDefinition, CardInstance,
    CastleFortification, GameState, PlayerState, ZoneState,
)
from duelmasters_ai.rules.castle_action import (
    fortify_castle, resolve_fortified_shield_departure,
)
from duelmasters_ai.rules.card_resolution import move_resolved_card
from duelmasters_ai.rules.status import DecisionStatus


class CastleActionTests(unittest.TestCase):
    def setUp(self):
        self.players = (PlayerState("p1"), PlayerState("p2"))
        self.castle1 = CardInstance("castle-1", "castle-def", "p1")
        self.castle2 = CardInstance("castle-2", "castle-def", "p1")
        self.shield = CardInstance("shield-1", "shield-def", "p1")
        self.catalog = CardCatalog((
            CardDefinition("castle-def", (
                CardFaceDefinition("front", "城", ("城",)),
            )),
            CardDefinition("shield-def", (
                CardFaceDefinition("front", "シールド", ("呪文",)),
            )),
        ))
        self.state = GameState(
            self.players,
            (
                ZoneState("hand-p1", (self.castle1, self.castle2), "p1"),
                ZoneState("shields-p1", (self.shield,), "p1"),
                ZoneState("hand-out", (), "p1"),
                ZoneState("graveyard-p1", (), "p1"),
            ),
            "p1",
        )

    def fortify(self, state=None, castle_id="castle-1", **kwargs):
        args = dict(
            card_catalog=self.catalog, player_id="p1",
            castle_instance_id=castle_id, shield_instance_id="shield-1",
            hand_zone_id="hand-p1", shield_zone_id="shields-p1",
            timing_verified=True, cost_payment_checked=True, cost_paid=True,
        )
        args.update(kwargs)
        return fortify_castle(self.state if state is None else state, **args)

    def test_fortify_moves_castle_from_hand_to_shield_zone(self):
        result = self.fortify()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.castle_fortifications,
                         (CastleFortification("castle-1", "shield-1"),))
        hand = next(z for z in result.game_state.zones if z.zone_id == "hand-p1")
        shields = next(z for z in result.game_state.zones if z.zone_id == "shields-p1")
        self.assertEqual(tuple(c.instance_id for c in hand.cards), ("castle-2",))
        self.assertEqual(tuple(c.instance_id for c in shields.cards),
                         ("shield-1", "castle-1"))

    def test_multiple_castles_can_fortify_the_same_shield(self):
        first = self.fortify()
        second = self.fortify(first.game_state, castle_id="castle-2")
        self.assertEqual(second.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(
            {item.castle_instance_id for item in second.game_state.castle_fortifications},
            {"castle-1", "castle-2"},
        )

    def test_unverified_timing_or_cost_fails_closed(self):
        timing = self.fortify(timing_verified=False)
        cost = self.fortify(cost_payment_checked=False)
        self.assertEqual(timing.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(cost.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(timing.game_state, self.state)
        self.assertEqual(cost.game_state, self.state)

    def test_cannot_fortify_without_an_existing_shield(self):
        state = GameState(
            self.players,
            (
                ZoneState("hand-p1", (self.castle1,), "p1"),
                ZoneState("shields-p1", (), "p1"),
                ZoneState("hand-out", (), "p1"),
                ZoneState("graveyard-p1", (), "p1"),
            ),
            "p1",
        )
        result = self.fortify(state)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_fortified_shield_cannot_use_single_card_mover(self):
        fortified = self.fortify().game_state
        result = move_resolved_card(
            fortified, player_id="p1", card_instance_id="shield-1",
            source_zone_id="shields-p1", destination_zone_id="hand-out",
            resolution_complete=True, destination_rule_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            destination_tapped=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, fortified)

    def test_shield_departure_waits_for_trigger_window_then_sends_castle_to_graveyard(self):
        fortified = self.fortify().game_state
        pending = resolve_fortified_shield_departure(
            fortified, shield_instance_id="shield-1",
            shield_zone_id="shields-p1", shield_destination_zone_id="hand-out",
            graveyard_zone_id="graveyard-p1",
            shield_departure_committed=True, shield_trigger_window_completed=False,
        )
        self.assertEqual(pending.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(pending.game_state, fortified)

        resolved = resolve_fortified_shield_departure(
            fortified, shield_instance_id="shield-1",
            shield_zone_id="shields-p1", shield_destination_zone_id="hand-out",
            graveyard_zone_id="graveyard-p1",
            shield_departure_committed=True, shield_trigger_window_completed=True,
        )
        self.assertEqual(resolved.decision.status, DecisionStatus.LEGAL)
        hand = next(z for z in resolved.game_state.zones if z.zone_id == "hand-out")
        graveyard = next(z for z in resolved.game_state.zones if z.zone_id == "graveyard-p1")
        self.assertEqual(tuple(c.instance_id for c in hand.cards), ("shield-1",))
        self.assertEqual(tuple(c.instance_id for c in graveyard.cards), ("castle-1",))
        self.assertEqual(resolved.game_state.castle_fortifications, ())

    def test_all_castles_on_departing_shield_move_to_graveyard(self):
        first = self.fortify()
        second = self.fortify(first.game_state, castle_id="castle-2")
        result = resolve_fortified_shield_departure(
            second.game_state, shield_instance_id="shield-1",
            shield_zone_id="shields-p1", shield_destination_zone_id="hand-out",
            graveyard_zone_id="graveyard-p1",
            shield_departure_committed=True, shield_trigger_window_completed=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        graveyard = next(z for z in result.game_state.zones if z.zone_id == "graveyard-p1")
        self.assertEqual({c.instance_id for c in graveyard.cards}, {"castle-1", "castle-2"})

    def test_shield_and_castle_can_both_move_directly_to_graveyard(self):
        fortified = self.fortify().game_state
        result = resolve_fortified_shield_departure(
            fortified, shield_instance_id="shield-1",
            shield_zone_id="shields-p1", shield_destination_zone_id="graveyard-p1",
            graveyard_zone_id="graveyard-p1",
            shield_departure_committed=True, shield_trigger_window_completed=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        graveyard = next(z for z in result.game_state.zones if z.zone_id == "graveyard-p1")
        self.assertEqual({c.instance_id for c in graveyard.cards}, {"shield-1", "castle-1"})

    def test_cannot_fortify_same_castle_twice(self):
        fortified = self.fortify().game_state
        result = self.fortify(fortified)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)


if __name__ == "__main__":
    unittest.main()

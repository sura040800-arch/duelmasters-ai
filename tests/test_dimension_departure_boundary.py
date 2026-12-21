import unittest

from duelmasters_ai.game import CardComposition, CardInstance, GameState, PlayerState, ZoneState
from duelmasters_ai.rules.card_resolution import move_resolved_card
from duelmasters_ai.rules.composition_effect_scope import selected_card_effect_targets
from duelmasters_ai.rules.status import DecisionStatus


class DimensionDepartureBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.players = (PlayerState("p1"), PlayerState("p2"))
        self.components = tuple(
            CardInstance(f"cell-{index}", f"dm26rp4-SEC00{index}", "p1")
            for index in range(1, 5)
        )
        self.composition = CardComposition(
            "quaon-gerdo",
            "dimension-super-creature",
            tuple(card.instance_id for card in self.components),
            effective_face_id="combined",
            controller_id="p1",
        )
        self.state = GameState(
            self.players,
            (
                ZoneState("battle", self.components, None),
                ZoneState("graveyard", (), "p1"),
            ),
            "p1",
            compositions=(self.composition,),
        )

    def test_selecting_one_physical_component_does_not_select_the_whole_creature(self):
        self.assertEqual(
            selected_card_effect_targets("cell-2"),
            ("cell-2",),
        )

    def test_single_card_movement_of_dimension_component_remains_unknown(self):
        result = move_resolved_card(
            self.state,
            player_id="p1",
            card_instance_id="cell-2",
            source_zone_id="battle",
            destination_zone_id="graveyard",
            resolution_complete=True,
            destination_rule_checked=True,
            movement_authorization_checked=True,
            movement_authorized=True,
            destination_tapped=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_component_selection_cannot_bypass_multi_card_departure_guard(self):
        selected = selected_card_effect_targets("cell-4")
        self.assertEqual(selected, ("cell-4",))
        result = move_resolved_card(
            self.state,
            player_id="p1",
            card_instance_id=selected[0],
            source_zone_id="battle",
            destination_zone_id="graveyard",
            resolution_complete=True,
            destination_rule_checked=True,
            movement_authorization_checked=True,
            movement_authorized=True,
            destination_tapped=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)


if __name__ == "__main__":
    unittest.main()

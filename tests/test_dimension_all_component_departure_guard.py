import unittest

from duelmasters_ai.game import CardComposition, CardInstance, GameState, PlayerState, ZoneState
from duelmasters_ai.rules.card_resolution import move_resolved_card
from duelmasters_ai.rules.status import DecisionStatus


class EveryDimensionComponentDepartureGuardTests(unittest.TestCase):
    def test_each_of_four_components_is_blocked_from_generic_single_card_mover(self):
        players = (PlayerState("p1"), PlayerState("p2"))
        components = tuple(
            CardInstance(f"cell-{index}", f"dm26rp4-SEC00{index}", "p1")
            for index in range(1, 5)
        )
        composition = CardComposition(
            "quaon-gerdo",
            "dimension-super-creature",
            tuple(card.instance_id for card in components),
            effective_face_id="combined",
            controller_id="p1",
        )
        state = GameState(
            players,
            (ZoneState("battle", components), ZoneState("graveyard", (), "p1")),
            "p1",
            compositions=(composition,),
        )

        for component in components:
            with self.subTest(component=component.instance_id):
                result = move_resolved_card(
                    state,
                    player_id="p1",
                    card_instance_id=component.instance_id,
                    source_zone_id="battle",
                    destination_zone_id="graveyard",
                    resolution_complete=True,
                    destination_rule_checked=True,
                    movement_authorization_checked=True,
                    movement_authorized=True,
                    destination_tapped=False,
                )
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertEqual(result.game_state, state)


if __name__ == "__main__":
    unittest.main()

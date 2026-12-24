import unittest

from duelmasters_ai.game.state import CardComposition, CardInstance, GameState, PlayerState, ZoneState
from duelmasters_ai.rules.attack_action import tap_declared_attacker, tap_declared_quaon_gerdo_attacker
from duelmasters_ai.rules.attack_declaration import AttackDeclaration
from duelmasters_ai.rules.status import DecisionStatus


class AttackActionTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (ZoneState("battle-p1", (CardInstance("a", "creature", "p1"),), "p1"),),
            "p1",
        )
        self.flow, decision = AttackDeclaration().select_attacker(
            "a", eligibility_verified=True
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)

    def test_taps_selected_attacker_and_increments_revision(self):
        result = tap_declared_attacker(
            self.state, self.flow, player_id="p1", battle_zone_id="battle-p1",
            attacker_eligibility_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertTrue(result.game_state.zones[0].cards[0].tapped)
        self.assertEqual(result.game_state.revision, 1)
        self.assertFalse(self.state.zones[0].cards[0].tapped)

    def test_attack_tap_preserves_multi_card_composition(self):
        cards = (
            CardInstance("a", "creature", "p1"),
            CardInstance("q1", "dimension-part-1", "p1"),
            CardInstance("q2", "dimension-part-2", "p1"),
        )
        composition = CardComposition(
            "quaon", "dimension_super_creature", ("q1", "q2"),
            effective_face_id="combined", controller_id="p1",
        )
        state = GameState(
            self.state.players,
            (ZoneState("battle-p1", cards, "p1"),),
            "p1",
            compositions=(composition,),
        )
        result = tap_declared_attacker(
            state, self.flow, player_id="p1", battle_zone_id="battle-p1",
            attacker_eligibility_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.game_state.compositions, (composition,))
        self.assertEqual(result.game_state.zones[0].cards[0].instance_id, "a")
        self.assertTrue(result.game_state.zones[0].cards[0].tapped)
        self.assertEqual(result.game_state.zones[0].cards[1:], cards[1:])

    def test_composed_attacker_does_not_tap_only_one_component(self):
        cards = (
            CardInstance("a", "dimension-part-1", "p1"),
            CardInstance("b", "dimension-part-2", "p1"),
            CardInstance("c", "dimension-part-3", "p1"),
            CardInstance("d", "dimension-part-4", "p1"),
        )
        composition = CardComposition(
            "quaon", "dimension_super_creature", ("a", "b", "c", "d"),
            effective_face_id="combined", controller_id="p1",
        )
        state = GameState(
            self.state.players,
            (ZoneState("battle-p1", cards, "p1"),),
            "p1",
            compositions=(composition,),
        )
        flow, decision = AttackDeclaration().select_attacker(
            "a", eligibility_verified=True
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        result = tap_declared_attacker(
            state, flow, player_id="p1", battle_zone_id="battle-p1",
            attacker_eligibility_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)
        self.assertTrue(all(not card.tapped for card in result.game_state.zones[0].cards))

    def test_quaon_gerdo_attack_taps_all_four_verified_component_cards(self):
        component_ids = ("q1", "q2", "q3", "q4")
        print_ids = (
            "dm26rp4-SEC001", "dm26rp4-SPR003",
            "dm26rp4-SEC003", "dm26rp4-SEC004",
        )
        cards = tuple(
            CardInstance(instance_id, print_id, "p2" if index == 3 else "p1")
            for index, (instance_id, print_id) in enumerate(zip(component_ids, print_ids))
        )
        composition = CardComposition(
            "quaon", "dimension_super_creature", component_ids,
            effective_face_id="combined", controller_id="p1",
        )
        state = GameState(
            self.state.players,
            (ZoneState("battle-p1", cards, None, __import__(
                "duelmasters_ai.game.state", fromlist=["ZoneKind"]
            ).ZoneKind.BATTLE),),
            "p1",
            compositions=(composition,),
        )
        flow, decision = AttackDeclaration().select_attacker(
            "quaon", eligibility_verified=True
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        result = tap_declared_quaon_gerdo_attacker(
            state, flow, player_id="p1", battle_zone_id="battle-p1",
            attacker_eligibility_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertTrue(all(card.tapped for card in result.game_state.zones[0].cards))
        self.assertEqual(result.game_state.compositions, (composition,))
        self.assertEqual(result.game_state.revision, 1)
        self.assertTrue(all(not card.tapped for card in state.zones[0].cards))

    def test_quaon_gerdo_attack_rejects_incomplete_composition_atomically(self):
        cards = tuple(
            CardInstance(f"q{i}", f"dm26rp4-SEC00{i}", "p1")
            for i in range(1, 4)
        )
        composition = CardComposition(
            "quaon", "dimension_super_creature", ("q1", "q2", "q3", "q4"),
            effective_face_id="combined", controller_id="p1",
        )
        state = GameState(
            self.state.players,
            (ZoneState("battle-p1", cards, None, __import__(
                "duelmasters_ai.game.state", fromlist=["ZoneKind"]
            ).ZoneKind.BATTLE),),
            "p1",
            compositions=(composition,),
        )
        flow, _ = AttackDeclaration().select_attacker(
            "quaon", eligibility_verified=True
        )
        result = tap_declared_quaon_gerdo_attacker(
            state, flow, player_id="p1", battle_zone_id="battle-p1",
            attacker_eligibility_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

    def test_unverified_eligibility_does_not_tap(self):
        result = tap_declared_attacker(
            self.state, self.flow, player_id="p1", battle_zone_id="battle-p1",
            attacker_eligibility_verified=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)

    def test_wrong_player_does_not_tap(self):
        result = tap_declared_attacker(
            self.state, self.flow, player_id="p2", battle_zone_id="battle-p1",
            attacker_eligibility_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)

    def test_already_tapped_attacker_does_not_change_state(self):
        state = GameState(
            self.state.players,
            (ZoneState("battle-p1", (CardInstance("a", "creature", "p1", True),), "p1"),),
            "p1",
        )
        result = tap_declared_attacker(
            state, self.flow, player_id="p1", battle_zone_id="battle-p1",
            attacker_eligibility_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, state)


if __name__ == "__main__":
    unittest.main()

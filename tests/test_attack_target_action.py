import unittest

from duelmasters_ai.game.state import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules.attack_target_action import declare_target_from_state
from duelmasters_ai.rules.attack_declaration import AttackDeclaration, AttackPhase
from duelmasters_ai.rules.status import DecisionStatus


class AttackTargetActionTests(unittest.TestCase):
    def setUp(self):
        self.flow, _ = AttackDeclaration().select_attacker("a", eligibility_verified=True)
        self.players = (PlayerState("p1"), PlayerState("p2"))
        self.tapped = GameState(
            self.players,
            (ZoneState("battle", (CardInstance("a", "creature", "p1", True),), "p1", ZoneKind.BATTLE),),
            "p1", 1,
        )

    def declare(self, state=None, **overrides):
        args = {
            "target_id": "p2",
            "target_is_player": True,
            "target_legality_verified": True,
            "battle_zone_id": "battle",
        }
        args.update(overrides)
        return declare_target_from_state(state or self.tapped, self.flow, **args)

    def test_opponent_player_target_is_recorded_in_local_sequence(self):
        result = self.declare()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.declaration.phase, AttackPhase.DECLARED)
        self.assertEqual(result.declaration.target_id, "p2")

    def test_tapped_opponent_card_is_unknown_without_audited_creature_type(self):
        state = GameState(
            self.players,
            (
                ZoneState("battle", (CardInstance("a", "creature", "p1", True),), "p1", ZoneKind.BATTLE),
                ZoneState("opponent-battle", (CardInstance("b", "definition-unknown", "p2", True),), "p2", ZoneKind.BATTLE),
            ),
            "p1", 1,
        )
        result = self.declare(state, target_id="b", target_is_player=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.declaration, self.flow)

    def test_untapped_attacker_is_not_accepted(self):
        state = GameState(
            self.players,
            (ZoneState("battle", (CardInstance("a", "creature", "p1"),), "p1", ZoneKind.BATTLE),),
            "p1", 1,
        )
        result = self.declare(state)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.declaration, self.flow)

    def test_nonexistent_or_self_player_target_is_rejected(self):
        for target in ("missing", "p1"):
            with self.subTest(target=target):
                result = self.declare(target_id=target)
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(result.declaration, self.flow)

    def test_card_target_must_be_unique_tapped_and_opponent_owned_in_battle_zone(self):
        cases = (
            (CardInstance("b", "creature", "p2", False),),
            (CardInstance("b", "creature", "p1", True),),
        )
        for card_tuple in cases:
            with self.subTest(cards=card_tuple):
                state = GameState(
                    self.players,
                    (
                        ZoneState("battle", (CardInstance("a", "creature", "p1", True),), "p1", ZoneKind.BATTLE),
                        ZoneState("opponent-battle", card_tuple, "p2", ZoneKind.BATTLE),
                    ),
                    "p1", 1,
                )
                result = self.declare(state, target_id="b", target_is_player=False)
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(result.declaration, self.flow)

    def test_invalid_target_types_and_zone_are_rejected(self):
        invalid = (
            {"target_id": 1},
            {"target_is_player": 1},
            {"battle_zone_id": ""},
            {"battle_zone_id": []},
            {"target_legality_verified": 1},
        )
        for changes in invalid:
            with self.subTest(changes=changes):
                result = self.declare(**changes)
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(result.declaration, self.flow)

    def test_missing_battle_zone_kind_is_unknown(self):
        state = GameState(
            self.players,
            (ZoneState("battle", (CardInstance("a", "creature", "p1", True),), "p1"),),
            "p1", 1,
        )
        result = self.declare(state)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.declaration, self.flow)


if __name__ == "__main__":
    unittest.main()

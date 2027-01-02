import unittest

from duelmasters_ai.game.state import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules.attack_target_action import declare_target_from_state
from duelmasters_ai.rules.attack_declaration import AttackDeclaration
from duelmasters_ai.rules.status import DecisionStatus


class AttackTargetActionTests(unittest.TestCase):
    def setUp(self):
        self.flow, _ = AttackDeclaration().select_attacker("a", eligibility_verified=True)
        self.untapped = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (ZoneState("battle", (CardInstance("a", "creature", "p1"),), "p1", ZoneKind.BATTLE),),
            "p1",
        )
        self.tapped = GameState(
            self.untapped.players,
            (ZoneState("battle", (CardInstance("a", "creature", "p1", True),), "p1", ZoneKind.BATTLE),),
            "p1", 1,
        )

    def test_malformed_state_returns_unknown_without_advancing(self):
        result = declare_target_from_state(
            None, self.flow, target_id="p2", target_is_player=True,
            target_legality_verified=True, battle_zone_id="battle",
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.declaration, self.flow)

    def test_malformed_declaration_returns_unknown_without_raising(self):
        result = declare_target_from_state(
            self.tapped, None, target_id="p2", target_is_player=True,
            target_legality_verified=True, battle_zone_id="battle",
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.declaration)

    def test_malformed_declaration_phase_and_attacker_id_return_unknown(self):
        malformed = (
            AttackDeclaration(phase="declare_target", attacker_id="a"),
            AttackDeclaration(attacker_id=7),
            AttackDeclaration(attacker_id="   "),
        )
        for declaration in malformed:
            with self.subTest(declaration=declaration):
                result = declare_target_from_state(
                    self.tapped, declaration, target_id="p2", target_is_player=True,
                    target_legality_verified=True, battle_zone_id="battle",
                )
                self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(result.declaration, declaration)

    def test_creature_target_must_be_opponents_tapped_battle_zone_card(self):
        valid_target_state = GameState(
            self.tapped.players,
            (
                self.tapped.zones[0],
                ZoneState("opponent-battle", (CardInstance("defender", "creature", "p2", True),), "p2", ZoneKind.BATTLE),
            ),
            "p1", 1,
        )
        result = declare_target_from_state(
            valid_target_state, self.flow, target_id="defender", target_is_player=False,
            target_legality_verified=True, battle_zone_id="battle",
        )
        # The observable 506.1e prerequisite passes, but audited legality
        # evidence is still absent, so production authorization remains UNKNOWN.
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIn("正式な攻撃先合法性", result.decision.reason)
        self.assertIs(result.declaration, self.flow)

    def test_creature_target_rejects_untapped_self_or_missing_card(self):
        states_and_targets = (
            (GameState(self.tapped.players, (self.tapped.zones[0], ZoneState(
                "opponent-battle", (CardInstance("defender", "creature", "p2", False),),
                "p2", ZoneKind.BATTLE)), "p1", 1), "defender"),
            (GameState(self.tapped.players, (self.tapped.zones[0], ZoneState(
                "own-battle", (CardInstance("own", "creature", "p1", True),),
                "p1", ZoneKind.BATTLE)), "p1", 1), "own"),
            (self.tapped, "missing"),
        )
        for state, target in states_and_targets:
            with self.subTest(target=target):
                result = declare_target_from_state(
                    state, self.flow, target_id=target, target_is_player=False,
                    target_legality_verified=True, battle_zone_id="battle",
                )
                self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertIn("相手のタップ状態クリーチャー", result.decision.reason)
                self.assertIs(result.declaration, self.flow)

    def test_caller_boolean_cannot_authorize_attack_target(self):
        result = declare_target_from_state(
            self.tapped, self.flow, target_id="p2", target_is_player=True,
            target_legality_verified=True, battle_zone_id="battle",
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.declaration, self.flow)
        self.assertEqual(result.declaration.phase.value, "declare_target")

    def test_attacker_must_be_in_verified_battle_zone(self):
        for kind in (ZoneKind.HAND, None):
            with self.subTest(kind=kind):
                state = GameState(
                    self.tapped.players,
                    (ZoneState("not-battle", (CardInstance("a", "creature", "p1", True),), "p1", kind),),
                    "p1", 1,
                )
                result = declare_target_from_state(
                    state, self.flow, target_id="p2", target_is_player=True,
                    target_legality_verified=True, battle_zone_id="not-battle",
                )
                self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(result.declaration, self.flow)

    def test_attacker_must_be_in_active_players_battle_zone(self):
        state = GameState(
            self.tapped.players,
            (ZoneState("battle", (CardInstance("a", "creature", "p1", True),), "p2", ZoneKind.BATTLE),),
            "p1", 1,
        )
        result = declare_target_from_state(
            state, self.flow, target_id="p2", target_is_player=True,
            target_legality_verified=True, battle_zone_id="battle",
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.declaration, self.flow)

    def test_player_target_must_be_a_known_opponent(self):
        for target in ("p1", "missing"):
            with self.subTest(target=target):
                result = declare_target_from_state(
                    self.tapped, self.flow, target_id=target, target_is_player=True,
                    target_legality_verified=True, battle_zone_id="battle",
                )
                self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(result.declaration, self.flow)

    def test_caller_cannot_claim_attacker_tapped_when_state_says_untapped(self):
        result = declare_target_from_state(
            self.untapped, self.flow, target_id="p2", target_is_player=True,
            target_legality_verified=True, battle_zone_id="battle",
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.declaration, self.flow)

    def test_unverified_target_is_not_committed(self):
        result = declare_target_from_state(
            self.tapped, self.flow, target_id="p2", target_is_player=True,
            target_legality_verified=False, battle_zone_id="battle",
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.declaration, self.flow)

    def test_non_boolean_target_acknowledgements_are_unknown_and_unchanged(self):
        for value in (1, "yes", None, False):
            with self.subTest(value=value):
                result = declare_target_from_state(
                    self.tapped, self.flow, target_id="p2", target_is_player=True,
                    target_legality_verified=value, battle_zone_id="battle",
                )
                self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertIs(result.declaration, self.flow)

    def test_non_boolean_target_kind_is_unknown_and_unchanged(self):
        result = declare_target_from_state(
            self.tapped, self.flow, target_id="p2", target_is_player=1,
            target_legality_verified=True, battle_zone_id="battle",
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIs(result.declaration, self.flow)

    def test_repeated_attempt_is_deterministic_and_does_not_advance(self):
        first = declare_target_from_state(
            self.tapped, self.flow, target_id="p2", target_is_player=True,
            target_legality_verified=True, battle_zone_id="battle",
        )
        second = declare_target_from_state(
            self.tapped, self.flow, target_id="p2", target_is_player=True,
            target_legality_verified=True, battle_zone_id="battle",
        )
        self.assertEqual(first.decision, second.decision)
        self.assertIs(first.declaration, self.flow)
        self.assertIs(second.declaration, self.flow)


if __name__ == "__main__":
    unittest.main()

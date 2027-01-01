import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules.attack_declaration_commit import commit_verified_attack_declaration
from duelmasters_ai.rules.status import DecisionStatus


class AttackDeclarationCommitTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("turn"), PlayerState("opponent")),
            (
                ZoneState(
                    "battle-turn",
                    (CardInstance("attacker", "attacker-def", "turn"),),
                    "turn",
                    kind=ZoneKind.BATTLE,
                ),
                ZoneState(
                    "battle-opponent",
                    (CardInstance("target", "target-def", "opponent", tapped=True,
                                  physical_orientation="horizontal"),),
                    "opponent",
                    kind=ZoneKind.BATTLE,
                ),
            ),
            "turn",
        )

    def test_tapped_attacker_is_illegal_and_state_is_unchanged(self):
        from dataclasses import replace
        zone = self.state.zones[0]
        tapped = replace(
            self.state,
            zones=(replace(zone, cards=(replace(zone.cards[0], tapped=True,
                                                  physical_orientation="horizontal"),)),
                   self.state.zones[1]),
        )
        updated, decision = commit_verified_attack_declaration(
            tapped,
            attacker_instance_id="attacker",
            target_player_id="opponent",
            execution_id="exec-1",
            event_id="attack-1",
            receipt=None,
            issuer=None,
        )
        self.assertIs(decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(updated, tapped)

    def test_untapped_creature_target_is_illegal_and_state_is_unchanged(self):
        from dataclasses import replace
        zone = self.state.zones[1]
        untapped = replace(
            self.state,
            zones=(self.state.zones[0],
                   replace(zone, cards=(replace(zone.cards[0], tapped=False,
                                                 physical_orientation="vertical"),))),
        )
        updated, decision = commit_verified_attack_declaration(
            untapped,
            attacker_instance_id="attacker",
            target_card_instance_id="target",
            execution_id="exec-2",
            event_id="attack-2",
            receipt=None,
            issuer=None,
        )
        self.assertIs(decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(updated, untapped)

    def test_missing_game_identity_is_unknown_and_state_is_unchanged(self):
        updated, decision = commit_verified_attack_declaration(
            self.state,
            attacker_instance_id="attacker",
            target_card_instance_id="target",
            execution_id="exec-3",
            event_id="attack-3",
            receipt=None,
            issuer=None,
        )
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(updated, self.state)

    def test_unknown_receipt_never_taps_attacker(self):
        class GameStateWithId(GameState):
            @property
            def game_id(self):
                return "game-1"

        state = GameStateWithId(
            self.state.players, self.state.zones, self.state.active_player_id, 0
        )
        updated, decision = commit_verified_attack_declaration(
            state,
            attacker_instance_id="attacker",
            target_card_instance_id="target",
            execution_id="exec-4",
            event_id="attack-4",
            receipt=None,
            issuer=None,
        )
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(updated, state)

    def test_issuer_exception_is_unknown_and_state_is_unchanged(self):
        class GameStateWithId(GameState):
            @property
            def game_id(self):
                return "game-1"

        class RaisingIssuer:
            def consume(self, receipt, expected_binding):
                raise RuntimeError("issuer unavailable")

        state = GameStateWithId(
            self.state.players, self.state.zones, self.state.active_player_id, 0
        )
        updated, decision = commit_verified_attack_declaration(
            state,
            attacker_instance_id="attacker",
            target_card_instance_id="target",
            execution_id="exec-5",
            event_id="attack-5",
            receipt=object(),
            issuer=RaisingIssuer(),
        )
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(updated, state)


if __name__ == "__main__":
    unittest.main()

import sys
import types
import unittest
from unittest.mock import patch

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

        # Supply valid effective faces so the test reaches target-tap validation
        # rather than stopping earlier at the attacker's missing-face UNKNOWN gate.
        attacker_zone, target_zone = self.state.zones
        attacker = replace(attacker_zone.cards[0], current_face_id="attacker-face")
        target = replace(
            target_zone.cards[0],
            tapped=False,
            physical_orientation="vertical",
            current_face_id="target-face",
        )
        untapped = replace(
            self.state,
            zones=(
                replace(attacker_zone, cards=(attacker,)),
                replace(target_zone, cards=(target,)),
            ),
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

    def test_missing_attacker_effective_face_is_unknown_and_state_is_unchanged(self):
        updated, decision = commit_verified_attack_declaration(
            self.state,
            attacker_instance_id="attacker",
            target_player_id="opponent",
            execution_id="exec-face-1",
            event_id="attack-face-1",
            receipt=None,
            issuer=None,
        )
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(updated, self.state)

    def test_missing_target_effective_face_is_unknown_and_state_is_unchanged(self):
        from dataclasses import replace

        class GameStateWithId(GameState):
            @property
            def game_id(self):
                return "game-face"

        attacker_zone, target_zone = self.state.zones
        attacker = replace(attacker_zone.cards[0], current_face_id="attacker-face")
        target = replace(target_zone.cards[0], current_face_id=None)
        state = GameStateWithId(
            self.state.players,
            (
                replace(attacker_zone, cards=(attacker,)),
                replace(target_zone, cards=(target,)),
            ),
            self.state.active_player_id,
            self.state.revision,
        )
        updated, decision = commit_verified_attack_declaration(
            state,
            attacker_instance_id="attacker",
            target_card_instance_id="target",
            execution_id="exec-face-2",
            event_id="attack-face-2",
            receipt=None,
            issuer=None,
        )
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(updated, state)

    def _shared_evidence_stub(self):
        class FakeEvidenceIssuer:
            pass

        class FakeEvidenceBinding:
            def __init__(self, **kwargs):
                self.values = kwargs

        class FakeEvidenceTarget:
            def __init__(self, **kwargs):
                self.values = kwargs

        return types.SimpleNamespace(
            OFFICIAL_RULE_VERSION="1.55",
            EvidenceActionKind=types.SimpleNamespace(ATTACK_DECLARATION="attack_declaration"),
            EvidenceBinding=FakeEvidenceBinding,
            EvidenceIssuer=FakeEvidenceIssuer,
            EvidenceTarget=FakeEvidenceTarget,
            EvidenceTargetKind=types.SimpleNamespace(PLAYER="player", CARD_INSTANCE="card_instance"),
        ), FakeEvidenceIssuer

    def test_issuer_exception_is_unknown_and_state_is_unchanged(self):
        class GameStateWithId(GameState):
            @property
            def game_id(self):
                return "game-1"

        evidence_module, issuer_type = self._shared_evidence_stub()

        class RaisingIssuer(issuer_type):
            def consume(self, receipt, expected_binding):
                self.expected_binding = expected_binding
                raise RuntimeError("issuer unavailable")

        from dataclasses import replace

        attacker_zone, target_zone = self.state.zones
        attacker = replace(attacker_zone.cards[0], current_face_id="attacker-face")
        target = replace(target_zone.cards[0], current_face_id="target-face")
        state = GameStateWithId(
            self.state.players,
            (
                replace(attacker_zone, cards=(attacker,)),
                replace(target_zone, cards=(target,)),
            ),
            self.state.active_player_id,
            0,
        )
        issuer = RaisingIssuer()
        with patch.dict(sys.modules, {"duelmasters_ai.rules.evidence": evidence_module}), patch.object(
            sys.modules["duelmasters_ai.rules"], "evidence", evidence_module, create=True
        ):
            updated, decision = commit_verified_attack_declaration(
                state,
                attacker_instance_id="attacker",
                target_card_instance_id="target",
                execution_id="exec-5",
                event_id="attack-5",
                receipt=object(),
                issuer=issuer,
            )
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(updated, state)
        self.assertEqual(issuer.expected_binding.values["game_id"], "game-1")
        self.assertEqual(issuer.expected_binding.values["state_revision"], 0)
        self.assertEqual(issuer.expected_binding.values["event_id"], "attack-5")
        self.assertIsNone(issuer.expected_binding.values.get("parent_event_id"))
        self.assertEqual(issuer.expected_binding.values["card_definition_id"], "attacker-def")
        self.assertIs(
            issuer.expected_binding.values["action_kind"],
            evidence_module.EvidenceActionKind.ATTACK_DECLARATION,
        )

    def test_non_shared_issuer_is_unknown_without_consumption(self):
        class GameStateWithId(GameState):
            @property
            def game_id(self):
                return "game-1"

        evidence_module, _ = self._shared_evidence_stub()

        class UntrustedIssuer:
            def consume(self, receipt, expected_binding):
                raise AssertionError("untrusted issuer must not be called")

        state = GameStateWithId(
            self.state.players, self.state.zones, self.state.active_player_id, 0
        )
        with patch.dict(sys.modules, {"duelmasters_ai.rules.evidence": evidence_module}), patch.object(
            sys.modules["duelmasters_ai.rules"], "evidence", evidence_module, create=True
        ):
            updated, decision = commit_verified_attack_declaration(
                state,
                attacker_instance_id="attacker",
                target_card_instance_id="target",
                execution_id="exec-6",
                event_id="attack-6",
                receipt=object(),
                issuer=UntrustedIssuer(),
            )
        self.assertIs(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(updated, state)


    def test_legal_shared_receipt_taps_attacker_and_advances_revision_once(self):
        from dataclasses import replace

        class GameStateWithId(GameState):
            @property
            def game_id(self):
                return "game-legal"

        evidence_module, issuer_type = self._shared_evidence_stub()
        evidence_module.EvidenceActionKind.ATTACK_DECLARATION = "ATTACK_DECLARATION"
        evidence_module.EvidenceTargetKind.PLAYER = "PLAYER"

        class LegalIssuer(issuer_type):
            def __init__(self):
                self.calls = 0
                self.expected_binding = None

            def consume(self, receipt, expected_binding):
                self.calls += 1
                self.expected_binding = expected_binding
                return RuleDecision(
                    DecisionStatus.LEGAL,
                    "test-only trusted evaluator result",
                    "test fixture",
                )

        attacker_zone, target_zone = self.state.zones
        attacker = replace(
            attacker_zone.cards[0],
            current_face_id="attacker-face",
            tapped=False,
            physical_orientation="vertical",
        )
        target = replace(
            target_zone.cards[0],
            current_face_id="target-face",
            tapped=True,
            physical_orientation="horizontal",
        )
        state = GameStateWithId(
            self.state.players,
            (
                replace(attacker_zone, cards=(attacker,)),
                replace(target_zone, cards=(target,)),
            ),
            self.state.active_player_id,
            7,
        )
        issuer = LegalIssuer()
        with patch.dict(sys.modules, {"duelmasters_ai.rules.evidence": evidence_module}), patch.object(
            sys.modules["duelmasters_ai.rules"], "evidence", evidence_module, create=True
        ):
            updated, decision = commit_verified_attack_declaration(
                state,
                attacker_instance_id="attacker",
                target_player_id="opponent",
                execution_id="exec-legal",
                event_id="attack-legal",
                receipt=object(),
                issuer=issuer,
            )

        self.assertIs(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(issuer.calls, 1)
        self.assertEqual(updated.revision, 8)
        self.assertIsNot(updated, state)
        self.assertEqual(updated.zones[0].cards[0].instance_id, "attacker")
        self.assertTrue(updated.zones[0].cards[0].tapped)
        self.assertEqual(updated.zones[0].cards[0].physical_orientation, "horizontal")
        self.assertEqual(updated.zones[1].cards[0].instance_id, "target")
        self.assertEqual(state.revision, 7)
        self.assertFalse(state.zones[0].cards[0].tapped)


if __name__ == "__main__":
    unittest.main()

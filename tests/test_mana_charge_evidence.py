import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules import DecisionStatus
from duelmasters_ai.rules.evidence import EvidenceIssuer
from duelmasters_ai.rules.mana_charge_evidence import consume_mana_charge_receipt


class ManaChargeEvidenceConsumerTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState(
                    "hand-p1",
                    (CardInstance("physical-1", "definition-1", "p1"),),
                    "p1",
                    ZoneKind.HAND,
                ),
                ZoneState("mana-p1", (), "p1", ZoneKind.MANA),
            ),
            "p1",
        )
        self.issuer = EvidenceIssuer()
        self.args = dict(
            issuer=self.issuer,
            player_id="p1",
            hand_zone_id="hand-p1",
            mana_zone_id="mana-p1",
            card_instance_id="physical-1",
            execution_id="exec-1",
            event_id="event-1",
        )

    def assert_unchanged(self, result):
        self.assertIs(result.game_state, self.state)
        self.assertEqual(result.game_state.revision, self.state.revision)
        self.assertEqual(result.game_state.zones, self.state.zones)
        self.assertEqual(result.game_state.zones[0].cards[0].instance_id, "physical-1")

    def test_missing_receipt_is_unknown_and_preserves_identical_state(self):
        result = consume_mana_charge_receipt(
            self.state, receipt=None, **self.args
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assert_unchanged(result)

    def test_forged_receipt_object_is_unknown_and_preserves_identical_state(self):
        result = consume_mana_charge_receipt(
            self.state, receipt=object(), **self.args
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assert_unchanged(result)

    def test_wrong_live_card_identity_is_unknown_and_preserves_identical_state(self):
        result = consume_mana_charge_receipt(
            self.state, receipt=None,
            **dict(self.args, card_instance_id="different-card"),
        )
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assert_unchanged(result)


if __name__ == "__main__":
    unittest.main()

import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules.card_play_resolution import resolve_basic_card_play
from duelmasters_ai.rules.status import DecisionStatus


class BasicCardPlayResolutionTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("hand", (CardInstance("c1", "def1", "p1"),), "p1", kind=ZoneKind.HAND),
                ZoneState("battle", (), None, kind=ZoneKind.BATTLE),
                ZoneState("graveyard", (), "p1", kind=ZoneKind.GRAVEYARD),
            ),
            "p1",
        )
        self.original_revision = self.state.revision
        self.original_zones = self.state.zones

    def resolve(self, **overrides):
        args = dict(
            card_kind="creature", card_kind_checked=True,
            player_id="p1", card_instance_id="c1", source_zone_id="hand",
            battle_zone_id="battle", graveyard_zone_id="graveyard",
            summon_completed=True, spell_text_processed_in_order=True,
            replacement_effects_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            creature_enters_tapped=False,
        )
        args.update(overrides)
        return resolve_basic_card_play(self.state, **args)

    def assert_unchanged(self, result):
        self.assertIs(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.result)
        self.assertEqual(self.state.revision, self.original_revision)
        self.assertIs(self.state.zones, self.original_zones)
        self.assertEqual(self.state.zones[0].cards[0].instance_id, "c1")
        self.assertEqual(self.state.zones[1].cards, ())
        self.assertEqual(self.state.zones[2].cards, ())

    def test_forged_positive_flags_cannot_move_creature(self):
        self.assert_unchanged(self.resolve())

    def test_forged_positive_flags_cannot_move_spell(self):
        self.assert_unchanged(self.resolve(
            card_kind="spell", summon_completed=False,
            spell_text_processed_in_order=True,
        ))

    def test_caller_claimed_no_movement_authority_is_not_a_rule_finding(self):
        self.assert_unchanged(self.resolve(movement_authorized=False))

    def test_unchecked_replacement_effects_do_not_move(self):
        self.assert_unchanged(self.resolve(replacement_effects_checked=False))

    def test_unknown_card_kind_does_not_move(self):
        self.assert_unchanged(self.resolve(card_kind="twin_pact"))

    def test_caller_claimed_completion_cannot_authorize_tapped_entry(self):
        self.assert_unchanged(self.resolve(creature_enters_tapped=True))


if __name__ == "__main__":
    unittest.main()

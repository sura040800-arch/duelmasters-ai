import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules.card_play_resolution import resolve_basic_card_play
from duelmasters_ai.rules.status import DecisionStatus


class BasicCardPlayResolutionTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("stack", (CardInstance("c1", "def1", "p1"),), "p1", kind=ZoneKind.HAND),
                ZoneState("battle", (), None, kind=ZoneKind.BATTLE),
                ZoneState("graveyard", (), "p1", kind=ZoneKind.GRAVEYARD),
            ),
            "p1",
        )

    def resolve(self, **kwargs):
        args = dict(
            card_kind="creature", card_kind_checked=True,
            player_id="p1", card_instance_id="c1", source_zone_id="stack",
            battle_zone_id="battle", graveyard_zone_id="graveyard",
            summon_completed=True, spell_text_processed_in_order=False,
            replacement_effects_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            creature_enters_tapped=False,
        )
        args.update(kwargs)
        return resolve_basic_card_play(self.state, **args)

    def test_creature_enters_battle_zone(self):
        result = self.resolve()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.result.game_state.zones[1].cards[0].instance_id, "c1")

    def test_creature_entry_phase_is_explicit(self):
        result = self.resolve(summon_completed=False)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.result, None)

    def test_spell_is_sent_to_graveyard_after_text_processing(self):
        result = self.resolve(
            card_kind="spell", summon_completed=False,
            spell_text_processed_in_order=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.result.game_state.zones[2].cards[0].instance_id, "c1")

    def test_spell_cannot_move_before_text_processing(self):
        result = self.resolve(card_kind="spell", summon_completed=False)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_unverified_destination_zone_kind_returns_unknown(self):
        from duelmasters_ai.game import ZoneKind
        wrong = GameState(
            self.state.players,
            (
                self.state.zones[0],
                ZoneState("battle", (), None, kind=ZoneKind.HAND),
                self.state.zones[2],
            ),
            "p1",
        )
        args = dict(
            card_kind="creature", card_kind_checked=True,
            player_id="p1", card_instance_id="c1", source_zone_id="stack",
            battle_zone_id="battle", graveyard_zone_id="graveyard",
            summon_completed=True, spell_text_processed_in_order=False,
            replacement_effects_checked=True,
            movement_authorization_checked=True, movement_authorized=True,
            creature_enters_tapped=False,
        )
        result = resolve_basic_card_play(wrong, **args)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertIsNone(result.result)

    def test_unverified_type_returns_unknown(self):
        result = self.resolve(card_kind_checked=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_unsupported_type_returns_unknown(self):
        result = self.resolve(card_kind="twin_pact")
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_unchecked_replacement_effects_return_unknown(self):
        result = self.resolve(replacement_effects_checked=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_unauthorized_move_is_rejected(self):
        result = self.resolve(movement_authorized=False)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_creature_entry_tapped_state_is_explicit(self):
        result = self.resolve(creature_enters_tapped=True)
        self.assertTrue(result.result.game_state.zones[1].cards[0].tapped)


if __name__ == "__main__":
    unittest.main()

import unittest

from duelmasters_ai.game.state import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules.eternal_ryusei_replacement import register_eternal_ryusei_discard_replacement
from duelmasters_ai.rules.replacement_effects import ReplacementEvent, ReplacementWindow
from duelmasters_ai.rules.status import DecisionStatus


class EternalRyuseiDiscardReplacementTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (ZoneState("p2-hand", (CardInstance("ryusei-1", "dmr02-s03", "p2"),), "p2", kind=ZoneKind.HAND),
             ZoneState("p2-grave", (), "p2", kind=ZoneKind.GRAVEYARD)),
            "p1",
        )
        self.window = ReplacementWindow(
            "p1", "p2", ReplacementEvent("discard-1", "ryusei-1", "discard from hand"),
        )

    def evaluate(self, **overrides):
        args = dict(
            replacement_window=self.window, card_instance_id="ryusei-1",
            card_definition_id="dmr02-s03", hand_zone_id="p2-hand",
            effect_controller_id="p1", effect_source_kind="creature_ability",
            discard_event_verified=True,
        )
        args.update(overrides)
        return register_eternal_ryusei_discard_replacement(self.state, **args)

    def test_opponents_creature_ability_registers_owner_controlled_candidate(self):
        decision, updated = self.evaluate()
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(len(updated.candidates), 1)
        candidate = updated.candidates[0]
        self.assertEqual(candidate.controller_id, "p2")
        self.assertEqual(candidate.source_card_instance_id, "ryusei-1")
        self.assertFalse(candidate.is_spell_self_replacement)

    def test_opponents_spell_is_supported(self):
        decision, updated = self.evaluate(effect_source_kind="spell")
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(len(updated.candidates), 1)

    def test_own_effect_does_not_match_opponent_condition(self):
        decision, unchanged = self.evaluate(effect_controller_id="p2")
        self.assertEqual(decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(unchanged, self.window)

    def test_non_spell_non_creature_ability_does_not_match(self):
        decision, unchanged = self.evaluate(effect_source_kind="battle_rule")
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, self.window)

    def test_unverified_discard_event_fails_closed(self):
        decision, unchanged = self.evaluate(discard_event_verified=False)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, self.window)

    def test_card_must_be_exact_event_subject(self):
        other = ReplacementWindow("p1", "p2", ReplacementEvent("other", "different-card", "discard"))
        decision, unchanged = self.evaluate(replacement_window=other)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, other)

    def test_card_must_be_in_owners_hand(self):
        state = GameState(
            self.state.players,
            (ZoneState("p2-hand", (), "p2", kind=ZoneKind.HAND),
             ZoneState("p2-grave", (CardInstance("ryusei-1", "dmr02-s03", "p2"),), "p2", kind=ZoneKind.GRAVEYARD)),
            "p1",
        )
        decision, unchanged = register_eternal_ryusei_discard_replacement(
            state, replacement_window=self.window, card_instance_id="ryusei-1",
            card_definition_id="dmr02-s03", hand_zone_id="p2-hand",
            effect_controller_id="p1", effect_source_kind="spell", discard_event_verified=True,
        )
        self.assertEqual(decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(unchanged, self.window)

    def test_unrecognized_printing_id_fails_closed(self):
        decision, unchanged = self.evaluate(card_definition_id="unknown-card-id")
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, self.window)

    def test_duplicate_registration_is_rejected_without_mutation(self):
        _, updated = self.evaluate()
        decision, unchanged = register_eternal_ryusei_discard_replacement(
            self.state, replacement_window=updated, card_instance_id="ryusei-1",
            card_definition_id="dmr02-s03", hand_zone_id="p2-hand",
            effect_controller_id="p1", effect_source_kind="spell", discard_event_verified=True,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, updated)


    def test_chosen_replacement_moves_card_to_battle_zone_untapped(self):
        from duelmasters_ai.rules.eternal_ryusei_replacement import apply_eternal_ryusei_discard_replacement
        _, registered = self.evaluate()
        state = GameState(
            self.state.players,
            (ZoneState("p2-hand", (CardInstance("ryusei-1", "dmr02-s03", "p2"),), "p2", kind=ZoneKind.HAND),
             ZoneState("p2-grave", (), "p2", kind=ZoneKind.GRAVEYARD),
             ZoneState("battle", (), None, kind=ZoneKind.BATTLE)),
            "p1",
        )
        result = apply_eternal_ryusei_discard_replacement(
            state, replacement_window=registered, player_id="p2",
            card_instance_id="ryusei-1", card_definition_id="dmr02-s03",
            hand_zone_id="p2-hand", battle_zone_id="battle",
            replacement_chosen=True, hand_zone_identity_verified=True,
            battle_zone_identity_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.replacement_window.event.status.value, "replaced")
        self.assertEqual(result.game_state.zones[0].cards, ())
        moved = result.game_state.zones[2].cards[0]
        self.assertEqual(moved.instance_id, "ryusei-1")
        self.assertFalse(moved.tapped)

    def test_replacement_cannot_apply_without_owner_choice(self):
        from duelmasters_ai.rules.eternal_ryusei_replacement import apply_eternal_ryusei_discard_replacement
        _, registered = self.evaluate()
        state = GameState(
            self.state.players,
            self.state.zones + (ZoneState("battle", (), None, kind=ZoneKind.BATTLE),),
            "p1",
        )
        result = apply_eternal_ryusei_discard_replacement(
            state, replacement_window=registered, player_id="p2",
            card_instance_id="ryusei-1", card_definition_id="dmr02-s03",
            hand_zone_id="p2-hand", battle_zone_id="battle",
            replacement_chosen=False, hand_zone_identity_verified=True,
            battle_zone_identity_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, state)
        self.assertEqual(result.replacement_window, registered)

    def test_unverified_battle_zone_identity_fails_closed(self):
        from duelmasters_ai.rules.eternal_ryusei_replacement import apply_eternal_ryusei_discard_replacement
        _, registered = self.evaluate()
        state = GameState(
            self.state.players,
            self.state.zones + (ZoneState("battle", (), None, kind=ZoneKind.BATTLE),),
            "p1",
        )
        result = apply_eternal_ryusei_discard_replacement(
            state, replacement_window=registered, player_id="p2",
            card_instance_id="ryusei-1", card_definition_id="dmr02-s03",
            hand_zone_id="p2-hand", battle_zone_id="battle",
            replacement_chosen=True, hand_zone_identity_verified=True,
            battle_zone_identity_verified=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)
        self.assertEqual(result.replacement_window, registered)

    def test_unverified_hand_zone_identity_fails_closed(self):
        from duelmasters_ai.rules.eternal_ryusei_replacement import apply_eternal_ryusei_discard_replacement
        _, registered = self.evaluate()
        state = GameState(
            self.state.players,
            self.state.zones + (ZoneState("battle", (), None, kind=ZoneKind.BATTLE),),
            "p1",
        )
        result = apply_eternal_ryusei_discard_replacement(
            state, replacement_window=registered, player_id="p2",
            card_instance_id="ryusei-1", card_definition_id="dmr02-s03",
            hand_zone_id="p2-hand", battle_zone_id="battle",
            replacement_chosen=True, hand_zone_identity_verified=False,
            battle_zone_identity_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)
        self.assertEqual(result.replacement_window, registered)

    def test_new_official_printing_id_is_supported(self):
        decision, updated = self.evaluate(card_definition_id="dmex17-Cho19")
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(len(updated.candidates), 1)


if __name__ == "__main__":
    unittest.main()

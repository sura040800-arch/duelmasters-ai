import unittest

from duelmasters_ai.game import CardInstance, CardComposition, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.rules.quaon_gerdo_attack import plan_quaon_gerdo_attack_ability
from duelmasters_ai.rules.status import DecisionStatus


class QuaonGerdoAttackPreflightTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("battle", (CardInstance("element", "creature", "p2"),), None, kind=ZoneKind.BATTLE),
                ZoneState("p2-hand", (CardInstance("hand", "spell", "p2"),), "p2", kind=ZoneKind.HAND),
                ZoneState("p2-mana", (CardInstance("mana", "card", "p2"),), "p2", kind=ZoneKind.MANA),
                ZoneState("p2-deck", (), "p2", kind=ZoneKind.DECK),
            ),
            "p1",
        )

    def plan(self, **overrides):
        args = dict(
            opponent_id="p2",
            battle_zone_id="battle",
            hand_zone_id="p2-hand",
            mana_zone_id="p2-mana",
            deck_zone_id="p2-deck",
            selected_element_instance_id="element",
            selected_hand_instance_id="hand",
            selected_mana_instance_id="mana",
            bottom_deck_order=("mana", "element", "hand"),
            attack_trigger_confirmed=True,
            official_card_text_checked=True,
            zone_identities_checked=True,
            selected_element_type_verified=True,
        )
        args.update(overrides)
        return plan_quaon_gerdo_attack_ability(self.state, **args)

    def test_verified_three_targets_and_any_permutation_make_preflight(self):
        result = self.plan()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.bottom_deck_order, ("mana", "element", "hand"))
        self.assertEqual(self.state.revision, 0)
        self.assertEqual(len(self.state.zones[0].cards), 1)

    def test_unverified_element_card_type_fails_closed(self):
        result = self.plan(selected_element_type_verified=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(self.state.revision, 0)

    def test_wrong_zone_for_hand_card_is_rejected(self):
        result = self.plan(selected_hand_instance_id="element")
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_duplicate_physical_card_cannot_fill_two_choices(self):
        result = self.plan(selected_mana_instance_id="hand")
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_non_opponent_card_is_rejected(self):
        result = self.plan(opponent_id="p1")
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)

    def test_invalid_order_is_unknown(self):
        result = self.plan(bottom_deck_order=("element", "element", "mana"))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_malformed_unhashable_card_id_fails_closed_without_exception(self):
        result = self.plan(selected_element_instance_id=["element"])
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_malformed_unhashable_order_entry_fails_closed_without_exception(self):
        result = self.plan(bottom_deck_order=("element", ["hand"], "mana"))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_missing_game_state_validation_fails_closed(self):
        result = plan_quaon_gerdo_attack_ability(
            object(),
            opponent_id="p2",
            battle_zone_id="battle",
            hand_zone_id="p2-hand",
            mana_zone_id="p2-mana",
            deck_zone_id="p2-deck",
            selected_element_instance_id="element",
            selected_hand_instance_id="hand",
            selected_mana_instance_id="mana",
            bottom_deck_order=("element", "hand", "mana"),
            attack_trigger_confirmed=True,
            official_card_text_checked=True,
            zone_identities_checked=True,
            selected_element_type_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_composition_component_selection_fails_closed(self):
        state = GameState(
            self.state.players,
            self.state.zones,
            self.state.active_player_id,
            compositions=(
                CardComposition(
                    composition_id="multi",
                    structure_kind="dimension_super_creature",
                    component_instance_ids=("element", "another"),
                    controller_id="p2",
                ),
            ),
        )
        args = dict(
            opponent_id="p2",
            battle_zone_id="battle",
            hand_zone_id="p2-hand",
            mana_zone_id="p2-mana",
            deck_zone_id="p2-deck",
            selected_element_instance_id="element",
            selected_hand_instance_id="hand",
            selected_mana_instance_id="mana",
            bottom_deck_order=("element", "hand", "mana"),
            attack_trigger_confirmed=True,
            official_card_text_checked=True,
            zone_identities_checked=True,
            selected_element_type_verified=True,
        )
        result = plan_quaon_gerdo_attack_ability(state, **args)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(state.revision, 0)


    def test_composed_element_selects_all_four_cards_and_validates_six_card_order(self):
        from duelmasters_ai.rules.quaon_gerdo_attack import plan_quaon_gerdo_attack_ability

        component_ids = ("q1", "q2", "q3", "q4")
        state = GameState(
            self.state.players,
            (
                ZoneState(
                    "battle",
                    tuple(CardInstance(i, f"cell-{i}", "p2") for i in component_ids),
                    None, kind=ZoneKind.BATTLE,
                ),
                self.state.zones[1],
                self.state.zones[2],
                self.state.zones[3],
            ),
            "p1",
            compositions=(CardComposition(
                "quaon-element", "dimension_super_creature", component_ids,
                effective_face_id="quaon-combined", controller_id="p2",
            ),),
        )
        result = plan_quaon_gerdo_attack_ability(
            state,
            opponent_id="p2",
            battle_zone_id="battle",
            hand_zone_id="p2-hand",
            mana_zone_id="p2-mana",
            deck_zone_id="p2-deck",
            selected_element_instance_id="q1",
            selected_hand_instance_id="hand",
            selected_mana_instance_id="mana",
            bottom_deck_order=("element", "hand", "mana"),
            bottom_deck_order_card_instance_ids=("hand", "q3", "q1", "mana", "q4", "q2"),
            selected_element_composition_id="quaon-element",
            attack_trigger_confirmed=True,
            official_card_text_checked=True,
            zone_identities_checked=True,
            selected_element_type_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.selected_element_card_instance_ids, component_ids)
        self.assertEqual(
            result.bottom_deck_card_order,
            ("hand", "q3", "q1", "mana", "q4", "q2"),
        )
        self.assertEqual(state.revision, 0)

    def test_wrong_official_zone_kind_is_rejected_even_when_zone_id_is_supplied(self):
        state = GameState(
            self.state.players,
            (
                ZoneState("battle", self.state.zones[0].cards, None, kind=ZoneKind.HAND),
                self.state.zones[1],
                self.state.zones[2],
                self.state.zones[3],
            ),
            "p1",
        )
        args = dict(
            opponent_id="p2",
            battle_zone_id="battle",
            hand_zone_id="p2-hand",
            mana_zone_id="p2-mana",
            deck_zone_id="p2-deck",
            selected_element_instance_id="element",
            selected_hand_instance_id="hand",
            selected_mana_instance_id="mana",
            bottom_deck_order=("element", "hand", "mana"),
            attack_trigger_confirmed=True,
            official_card_text_checked=True,
            zone_identities_checked=True,
            selected_element_type_verified=True,
        )
        result = plan_quaon_gerdo_attack_ability(state, **args)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(state.revision, 0)

    def test_composed_element_requires_every_component_to_be_in_opponent_battle_zone(self):
        component_ids = ("q1", "q2", "q3", "q4")
        state = GameState(
            self.state.players,
            (
                ZoneState(
                    "battle",
                    tuple(CardInstance(i, f"cell-{i}", "p2") for i in component_ids[:3]),
                    None, kind=ZoneKind.BATTLE,
                ),
                ZoneState("other", (CardInstance("q4", "cell-q4", "p2"),), "p2", ZoneKind.GRAVEYARD),
                self.state.zones[1],
                self.state.zones[2],
                self.state.zones[3],
            ),
            "p1",
            compositions=(CardComposition(
                "quaon-element", "dimension_super_creature", component_ids,
                effective_face_id="quaon-combined", controller_id="p2",
            ),),
        )
        result = plan_quaon_gerdo_attack_ability(
            state,
            opponent_id="p2",
            battle_zone_id="battle",
            hand_zone_id="p2-hand",
            mana_zone_id="p2-mana",
            deck_zone_id="p2-deck",
            selected_element_instance_id="q1",
            selected_hand_instance_id="hand",
            selected_mana_instance_id="mana",
            bottom_deck_order=("element", "hand", "mana"),
            bottom_deck_order_card_instance_ids=("q1", "q2", "q3", "q4", "hand", "mana"),
            selected_element_composition_id="quaon-element",
            attack_trigger_confirmed=True,
            official_card_text_checked=True,
            zone_identities_checked=True,
            selected_element_type_verified=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(state.revision, 0)

    def test_resolver_moves_three_selected_cards_in_opponent_order(self):
        from duelmasters_ai.rules.quaon_gerdo_attack import resolve_quaon_gerdo_attack_ability

        state = GameState(
            self.state.players,
            (
                self.state.zones[0],
                self.state.zones[1],
                self.state.zones[2],
                ZoneState("p2-deck", (CardInstance("top", "card", "p2"),), "p2", kind=ZoneKind.DECK),
            ),
            "p1",
        )
        result = resolve_quaon_gerdo_attack_ability(
            state,
            opponent_id="p2",
            battle_zone_id="battle",
            hand_zone_id="p2-hand",
            mana_zone_id="p2-mana",
            deck_zone_id="p2-deck",
            selected_element_instance_id="element",
            selected_hand_instance_id="hand",
            selected_mana_instance_id="mana",
            bottom_deck_order=("mana", "element", "hand"),
            attack_trigger_confirmed=True,
            official_card_text_checked=True,
            zone_identities_checked=True,
            selected_element_type_verified=True,
            effect_resolution_complete=True,
            destination_rule_checked=True,
            replacement_effects_checked=True,
            no_replacement_applies=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        deck = next(z for z in result.game_state.zones if z.zone_id == "p2-deck")
        self.assertEqual(tuple(c.instance_id for c in deck.cards),
                         ("top", "mana", "element", "hand"))
        self.assertEqual(state.revision, 0)
        self.assertEqual(result.game_state.revision, 1)

    def test_resolver_uses_exact_validated_physical_card_order(self):
        from duelmasters_ai.rules.quaon_gerdo_attack import resolve_quaon_gerdo_attack_ability

        state = GameState(
            self.state.players,
            (
                self.state.zones[0],
                self.state.zones[1],
                self.state.zones[2],
                ZoneState("p2-deck", (CardInstance("top", "card", "p2"),), "p2", kind=ZoneKind.DECK),
            ),
            "p1",
        )
        explicit_order = ("hand", "element", "mana")
        result = resolve_quaon_gerdo_attack_ability(
            state,
            opponent_id="p2",
            battle_zone_id="battle",
            hand_zone_id="p2-hand",
            mana_zone_id="p2-mana",
            deck_zone_id="p2-deck",
            selected_element_instance_id="element",
            selected_hand_instance_id="hand",
            selected_mana_instance_id="mana",
            bottom_deck_order=("mana", "element", "hand"),
            bottom_deck_order_card_instance_ids=explicit_order,
            attack_trigger_confirmed=True,
            official_card_text_checked=True,
            zone_identities_checked=True,
            selected_element_type_verified=True,
            effect_resolution_complete=True,
            destination_rule_checked=True,
            replacement_effects_checked=True,
            no_replacement_applies=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        deck = next(z for z in result.game_state.zones if z.zone_id == "p2-deck")
        self.assertEqual(
            tuple(card.instance_id for card in deck.cards),
            ("top",) + explicit_order,
        )

    def test_resolver_does_not_move_cards_when_replacement_status_is_unknown(self):
        from duelmasters_ai.rules.quaon_gerdo_attack import resolve_quaon_gerdo_attack_ability

        result = resolve_quaon_gerdo_attack_ability(
            self.state,
            opponent_id="p2",
            battle_zone_id="battle",
            hand_zone_id="p2-hand",
            mana_zone_id="p2-mana",
            deck_zone_id="p2-deck",
            selected_element_instance_id="element",
            selected_hand_instance_id="hand",
            selected_mana_instance_id="mana",
            bottom_deck_order=("element", "hand", "mana"),
            attack_trigger_confirmed=True,
            official_card_text_checked=True,
            zone_identities_checked=True,
            selected_element_type_verified=True,
            effect_resolution_complete=True,
            destination_rule_checked=True,
            replacement_effects_checked=False,
            no_replacement_applies=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, self.state)


    def test_composed_element_resolution_moves_all_six_cards_atomically(self):
        from duelmasters_ai.rules.quaon_gerdo_attack import resolve_quaon_gerdo_attack_ability

        component_ids = ("q1", "q2", "q3", "q4")
        state = GameState(
            self.state.players,
            (
                ZoneState(
                    "battle",
                    tuple(CardInstance(i, f"cell-{i}", "p2") for i in component_ids),
                    None, kind=ZoneKind.BATTLE,
                ),
                self.state.zones[1],
                self.state.zones[2],
                ZoneState("p2-deck", (CardInstance("top", "card", "p2"),), "p2", kind=ZoneKind.DECK),
            ),
            "p1",
            compositions=(CardComposition(
                "quaon-element", "dimension_super_creature", component_ids,
                effective_face_id="quaon-combined", controller_id="p2",
            ),),
        )
        order = ("hand", "q3", "q1", "mana", "q4", "q2")
        result = resolve_quaon_gerdo_attack_ability(
            state,
            opponent_id="p2",
            battle_zone_id="battle",
            hand_zone_id="p2-hand",
            mana_zone_id="p2-mana",
            deck_zone_id="p2-deck",
            selected_element_instance_id="q1",
            selected_hand_instance_id="hand",
            selected_mana_instance_id="mana",
            bottom_deck_order=("element", "hand", "mana"),
            selected_element_composition_id="quaon-element",
            bottom_deck_order_card_instance_ids=order,
            attack_trigger_confirmed=True,
            official_card_text_checked=True,
            zone_identities_checked=True,
            selected_element_type_verified=True,
            effect_resolution_complete=True,
            destination_rule_checked=True,
            replacement_effects_checked=True,
            no_replacement_applies=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        deck = next(z for z in result.game_state.zones if z.zone_id == "p2-deck")
        self.assertEqual(
            tuple(card.instance_id for card in deck.cards),
            ("top",) + order,
        )
        self.assertEqual(result.game_state.compositions, ())
        self.assertEqual(state.revision, 0)
        self.assertEqual(result.game_state.revision, 1)
        for zone_id in ("battle", "p2-hand", "p2-mana"):
            zone = next(z for z in result.game_state.zones if z.zone_id == zone_id)
            self.assertEqual(zone.cards, ())

    def test_composed_element_resolution_stops_if_replacement_unknown(self):
        from duelmasters_ai.rules.quaon_gerdo_attack import resolve_quaon_gerdo_attack_ability

        component_ids = ("q1", "q2", "q3", "q4")
        state = GameState(
            self.state.players,
            (
                ZoneState(
                    "battle",
                    tuple(CardInstance(i, f"cell-{i}", "p2") for i in component_ids),
                    None, kind=ZoneKind.BATTLE,
                ),
                self.state.zones[1],
                self.state.zones[2],
                self.state.zones[3],
            ),
            "p1",
            compositions=(CardComposition(
                "quaon-element", "dimension_super_creature", component_ids,
                effective_face_id="quaon-combined", controller_id="p2",
            ),),
        )
        result = resolve_quaon_gerdo_attack_ability(
            state,
            opponent_id="p2",
            battle_zone_id="battle",
            hand_zone_id="p2-hand",
            mana_zone_id="p2-mana",
            deck_zone_id="p2-deck",
            selected_element_instance_id="q1",
            selected_hand_instance_id="hand",
            selected_mana_instance_id="mana",
            bottom_deck_order=("element", "hand", "mana"),
            selected_element_composition_id="quaon-element",
            bottom_deck_order_card_instance_ids=("q1", "q2", "q3", "q4", "hand", "mana"),
            attack_trigger_confirmed=True,
            official_card_text_checked=True,
            zone_identities_checked=True,
            selected_element_type_verified=True,
            effect_resolution_complete=True,
            destination_rule_checked=True,
            replacement_effects_checked=False,
            no_replacement_applies=False,
        )
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.game_state, state)

if __name__ == "__main__":
    unittest.main()


class QuaonGerdoQueuedResolutionTests(unittest.TestCase):
    def test_declared_trigger_resolves_composed_element_and_closes_queue_atomically(self):
        from duelmasters_ai.game import CardComposition
        from duelmasters_ai.rules.quaon_gerdo_attack import resolve_declared_quaon_gerdo_attack_trigger
        from duelmasters_ai.rules.triggers import PendingTrigger, TriggerQueue, TriggerStatus

        component_ids = ("q1", "q2", "q3", "q4")
        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState(
                    "battle",
                    tuple(CardInstance(i, f"cell-{i}", "p2") for i in component_ids),
                    None, kind=ZoneKind.BATTLE,
                ),
                ZoneState("p2-hand", (CardInstance("hand", "spell", "p2"),), "p2", kind=ZoneKind.HAND),
                ZoneState("p2-mana", (CardInstance("mana", "card", "p2"),), "p2", kind=ZoneKind.MANA),
                ZoneState("p2-deck", (), "p2", kind=ZoneKind.DECK),
            ),
            "p1",
            compositions=(CardComposition(
                "quaon-element", "dimension_super_creature", component_ids,
                effective_face_id="quaon-combined", controller_id="p2",
            ),),
        )
        queue = TriggerQueue((PendingTrigger(
            "attack:event-1:quaon-element:attack-ability",
            "p1", "quaon-element", "公式カード情報《境界主クゥオーン・ゲルド》",
        ),))
        result = resolve_declared_quaon_gerdo_attack_trigger(
            state, queue,
            trigger_id="attack:event-1:quaon-element:attack-ability",
            declaring_player_id="p1",
            turn_player_id="p1",
            non_turn_player_id="p2",
            opponent_id="p2",
            battle_zone_id="battle",
            hand_zone_id="p2-hand",
            mana_zone_id="p2-mana",
            deck_zone_id="p2-deck",
            selected_element_instance_id="q1",
            selected_hand_instance_id="hand",
            selected_mana_instance_id="mana",
            bottom_deck_order=("element", "hand", "mana"),
            selected_element_composition_id="quaon-element",
            bottom_deck_order_card_instance_ids=("hand", "q3", "q1", "mana", "q4", "q2"),
            destination_rule_checked=True,
            replacement_effects_checked=True,
            no_replacement_applies=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL, result.decision.reason)
        self.assertEqual(result.queue.triggers[0].status, TriggerStatus.RESOLVED)
        deck = next(zone for zone in result.game_state.zones if zone.zone_id == "p2-deck")
        self.assertEqual(
            tuple(card.instance_id for card in deck.cards),
            ("hand", "q3", "q1", "mana", "q4", "q2"),
        )
        self.assertEqual(result.game_state.revision, state.revision + 1)

    def test_wrong_controller_cannot_declare_or_move_cards(self):
        from duelmasters_ai.game import CardComposition
        from duelmasters_ai.rules.quaon_gerdo_attack import resolve_declared_quaon_gerdo_attack_trigger
        from duelmasters_ai.rules.triggers import PendingTrigger, TriggerQueue, TriggerStatus

        component_ids = ("q1", "q2", "q3", "q4")
        state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (
                ZoneState("battle", tuple(CardInstance(i, f"cell-{i}", "p2") for i in component_ids), None, kind=ZoneKind.BATTLE),
                ZoneState("p2-hand", (CardInstance("hand", "spell", "p2"),), "p2", kind=ZoneKind.HAND),
                ZoneState("p2-mana", (CardInstance("mana", "card", "p2"),), "p2", kind=ZoneKind.MANA),
                ZoneState("p2-deck", (), "p2", kind=ZoneKind.DECK),
            ),
            "p1",
            compositions=(CardComposition(
                "quaon-element", "dimension_super_creature", component_ids,
                effective_face_id="quaon-combined", controller_id="p1",
            ),),
        )
        queue = TriggerQueue((PendingTrigger("trigger-1", "p1", "quaon-element", "official"),))
        result = resolve_declared_quaon_gerdo_attack_trigger(
            state, queue,
            trigger_id="trigger-1",
            declaring_player_id="p2",
            turn_player_id="p1",
            non_turn_player_id="p2",
            opponent_id="p2",
            battle_zone_id="battle",
            hand_zone_id="p2-hand",
            mana_zone_id="p2-mana",
            deck_zone_id="p2-deck",
            selected_element_instance_id="q1",
            selected_hand_instance_id="hand",
            selected_mana_instance_id="mana",
            bottom_deck_order=("element", "hand", "mana"),
            selected_element_composition_id="quaon-element",
            bottom_deck_order_card_instance_ids=("q1", "q2", "q3", "q4", "hand", "mana"),
            destination_rule_checked=True,
            replacement_effects_checked=True,
            no_replacement_applies=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, state)
        self.assertEqual(result.queue, queue)
        self.assertEqual(result.queue.triggers[0].status, TriggerStatus.PENDING)

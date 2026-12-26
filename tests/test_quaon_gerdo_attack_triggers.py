import unittest

from duelmasters_ai.game import CardInstance, GameState, PlayerState, ZoneKind, ZoneState
from duelmasters_ai.game.card_definition import (
    AbilityDefinition, AbilityKind, CardCatalog, CardDefinition, CardFaceDefinition,
)
from duelmasters_ai.game.state import CardComposition
from duelmasters_ai.rules.dimension_cards import (
    QUAON_GERDO_COMBINED_DEFINITION, QUAON_GERDO_COMBINED_FACE,
)
from duelmasters_ai.rules.quaon_gerdo_attack_triggers import (
    QUAON_GERDO_ATTACK_TEXT, collect_quaon_gerdo_attack_trigger,
    collect_quaon_gerdo_attack_trigger_from_declaration,
)
from duelmasters_ai.rules.status import DecisionStatus
from duelmasters_ai.rules.triggers import TriggerQueue


class QuaonGerdoAttackTriggerTests(unittest.TestCase):
    def setUp(self):
        ids = ("q1", "q2", "q3", "q4")
        definitions = (
            "dm26rp4-SEC001", "dm26rp4-SEC002",
            "dm26rp4-SEC003", "dm26rp4-SEC004",
        )
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (ZoneState(
                "battle",
                tuple(CardInstance(i, d, "p1") for i, d in zip(ids, definitions)),
                None, ZoneKind.BATTLE,
            ),),
            "p1",
            compositions=(CardComposition(
                "quaon-1", "dimension_super_creature", ids,
                effective_face_id=QUAON_GERDO_COMBINED_FACE,
                controller_id="p1",
            ),),
        )
        face = CardFaceDefinition(
            QUAON_GERDO_COMBINED_FACE, "境界主クゥオーン・ゲルド",
            ("クリーチャー",), ("闇",), 1, 666666,
            printed_text=QUAON_GERDO_ATTACK_TEXT,
        )
        self.catalog = CardCatalog((CardDefinition(
            QUAON_GERDO_COMBINED_DEFINITION,
            (face,),
            (AbilityDefinition(
                "quaon-attack", QUAON_GERDO_COMBINED_FACE,
                AbilityKind.TRIGGERED, QUAON_GERDO_ATTACK_TEXT,
            ),),
        ),))

    def collect(self, **changes):
        args = dict(
            catalog=self.catalog, queue=TriggerQueue(),
            composition_id="quaon-1", battle_zone_id="battle",
            attack_event_id="attack-42",
            attack_declaration_verified=True,
            declaration_snapshot_verified=True,
            ability_active_at_declaration=True,
            trigger_condition_verified=True,
            trigger_condition_matched=True,
        )
        args.update(changes)
        return collect_quaon_gerdo_attack_trigger(self.state, **args)

    def test_one_composed_attacker_adds_one_attack_trigger(self):
        result = self.collect()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(len(result.queue.triggers), 1)
        self.assertEqual(result.queue.triggers[0].source_card_id, "quaon-1")
        self.assertEqual(result.queue.triggers[0].controller_id, "p1")

    def test_duplicate_same_attack_event_is_not_queued_twice(self):
        first = self.collect()
        second = collect_quaon_gerdo_attack_trigger(
            self.state, catalog=self.catalog, queue=first.queue,
            composition_id="quaon-1", battle_zone_id="battle",
            attack_event_id="attack-42", attack_declaration_verified=True,
            declaration_snapshot_verified=True, ability_active_at_declaration=True,
            trigger_condition_verified=True, trigger_condition_matched=True,
        )
        self.assertEqual(second.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(second.queue, first.queue)

    def test_missing_attack_time_snapshot_fails_closed(self):
        result = self.collect(declaration_snapshot_verified=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.queue.triggers, ())

    def test_unverified_trigger_condition_fails_closed(self):
        result = self.collect(trigger_condition_verified=False)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.queue.triggers, ())

    def test_inactive_or_unmatched_ability_does_not_trigger(self):
        for changes in (
            {"ability_active_at_declaration": False},
            {"trigger_condition_matched": False},
        ):
            with self.subTest(changes=changes):
                result = self.collect(**changes)
                self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
                self.assertEqual(result.queue.triggers, ())

    def test_spell_side_or_wrong_text_does_not_match_attack_ability(self):
        face = CardFaceDefinition(
            QUAON_GERDO_COMBINED_FACE, "境界主クゥオーン・ゲルド",
            ("クリーチャー",), ("闇",), 1, 666666,
            printed_text="別の能力。",
        )
        catalog = CardCatalog((CardDefinition(
            QUAON_GERDO_COMBINED_DEFINITION, (face,),
            (AbilityDefinition(
                "wrong", QUAON_GERDO_COMBINED_FACE,
                AbilityKind.TRIGGERED, "別の能力。",
            ),),
        ),))
        result = self.collect(catalog=catalog)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.queue.triggers, ())


    def test_integrated_collector_requires_declared_attack_and_four_tapped_components(self):
        from dataclasses import replace
        from duelmasters_ai.rules.attack_declaration import AttackDeclaration, AttackPhase

        ids = ("q1", "q2", "q3", "q4")
        tapped_state = replace(
            self.state,
            zones=(replace(
                self.state.zones[0],
                cards=tuple(replace(card, tapped=True) for card in self.state.zones[0].cards),
            ),),
        )
        declaration = AttackDeclaration(
            phase=AttackPhase.DECLARED,
            attacker_id="quaon-1",
            target_id="p2",
            target_is_player=True,
        )
        result = collect_quaon_gerdo_attack_trigger_from_declaration(
            tapped_state, declaration, catalog=self.catalog, queue=TriggerQueue(),
            battle_zone_id="battle", attack_event_id="attack-integrated-1",
            ability_active_at_declaration=True,
        )
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(len(result.queue.triggers), 1)

        untapped = collect_quaon_gerdo_attack_trigger_from_declaration(
            self.state, declaration, catalog=self.catalog, queue=TriggerQueue(),
            battle_zone_id="battle", attack_event_id="attack-integrated-2",
            ability_active_at_declaration=True,
        )
        self.assertEqual(untapped.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(untapped.queue.triggers, ())

    def test_integrated_collector_rejects_unfinished_or_wrong_attacker_declaration(self):
        from dataclasses import replace
        from duelmasters_ai.rules.attack_declaration import AttackDeclaration, AttackPhase

        tapped_state = replace(
            self.state,
            zones=(replace(
                self.state.zones[0],
                cards=tuple(replace(card, tapped=True) for card in self.state.zones[0].cards),
            ),),
        )
        for declaration in (
            AttackDeclaration(phase=AttackPhase.DECLARE_TARGET, attacker_id="quaon-1"),
            AttackDeclaration(phase=AttackPhase.DECLARED, attacker_id="other", target_id="p2", target_is_player=True),
        ):
            result = collect_quaon_gerdo_attack_trigger_from_declaration(
                tapped_state, declaration, catalog=self.catalog, queue=TriggerQueue(),
                battle_zone_id="battle", attack_event_id="attack-integrated-invalid",
                ability_active_at_declaration=True,
            )
            self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
            self.assertEqual(result.queue.triggers, ())


if __name__ == "__main__":
    unittest.main()


    def test_full_attack_declaration_tap_and_trigger_collection_chain(self):
        from duelmasters_ai.rules.attack_action import tap_declared_quaon_gerdo_attacker
        from duelmasters_ai.rules.attack_declaration import AttackDeclaration

        declaration, decision = AttackDeclaration().select_attacker(
            "quaon-1", eligibility_verified=True
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)

        tapped = tap_declared_quaon_gerdo_attacker(
            self.state, declaration,
            player_id="p1",
            battle_zone_id="battle",
            attacker_eligibility_verified=True,
        )
        self.assertEqual(tapped.decision.status, DecisionStatus.LEGAL)
        self.assertTrue(all(card.tapped for card in tapped.game_state.zones[0].cards))

        declared, decision = declaration.declare_target(
            "p2", target_is_player=True,
            target_legality_verified=True,
            attacker_tapped=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)

        collected = collect_quaon_gerdo_attack_trigger_from_declaration(
            tapped.game_state, declared,
            catalog=self.catalog,
            queue=TriggerQueue(),
            battle_zone_id="battle",
            attack_event_id="full-chain-1",
            ability_active_at_declaration=True,
        )
        self.assertEqual(collected.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(len(collected.queue.triggers), 1)
        self.assertEqual(collected.queue.triggers[0].source_card_id, "quaon-1")
        self.assertEqual(tapped.game_state.revision, self.state.revision + 1)


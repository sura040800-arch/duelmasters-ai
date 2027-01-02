import unittest

from duelmasters_ai.rules.quaon_gerdo_snapshot_trigger import (
    collect_quaon_gerdo_attack_trigger_from_snapshot,
)
from duelmasters_ai.rules.triggers import TriggerQueue


class QuaonGerdoSnapshotTriggerTests(unittest.TestCase):
    def test_rejects_unverified_game_state(self):
        queue = TriggerQueue()
        result = collect_quaon_gerdo_attack_trigger_from_snapshot(
            None, None, catalog=None, queue=queue,
            battle_zone_id="battle", attack_event_id="attack-1",
            ability_snapshot=None,
        )
        self.assertIs(result.queue, queue)
        self.assertIsNone(result.trigger_id)
        self.assertEqual(result.decision.status.value, "unknown")

    def test_rejects_caller_constructed_snapshot(self):
        from duelmasters_ai.game.state import GameState, PlayerState
        from duelmasters_ai.rules.ability_event_snapshot import AbilityEventSnapshot
        from duelmasters_ai.rules.attack_declaration import AttackDeclaration, AttackPhase

        state = GameState(
            players=(PlayerState("p1"),),
            zones=(),
            active_player_id="p1",
        )
        declaration = AttackDeclaration(
            phase=AttackPhase.DECLARED,
            attacker_id="composition-1",
            target_id="player-1",
            target_is_player=True,
        )
        snapshot = AbilityEventSnapshot(
            subject_instance_id="composition-1",
            event_id="attack-1",
            effective_ability_ids=frozenset({"quaon-attack"}),
            applied_effect_ids=(),
        )
        queue = TriggerQueue()
        result = collect_quaon_gerdo_attack_trigger_from_snapshot(
            state, declaration, catalog=None, queue=queue,
            battle_zone_id="battle", attack_event_id="attack-1",
            ability_snapshot=snapshot,
        )
        self.assertIs(result.queue, queue)
        self.assertIsNone(result.trigger_id)
        self.assertEqual(result.decision.status.value, "unknown")

    def test_rejects_missing_snapshot(self):
        from duelmasters_ai.game.state import GameState, PlayerState
        from duelmasters_ai.rules.attack_declaration import AttackDeclaration, AttackPhase

        state = GameState(
            players=(PlayerState("p1"),),
            zones=(),
            active_player_id="p1",
        )
        declaration = AttackDeclaration(
            phase=AttackPhase.DECLARED,
            attacker_id="composition-1",
            target_id="player-1",
            target_is_player=True,
        )
        queue = TriggerQueue()
        result = collect_quaon_gerdo_attack_trigger_from_snapshot(
            state, declaration, catalog=None, queue=queue,
            battle_zone_id="battle", attack_event_id="attack-1",
            ability_snapshot=None,
        )
        self.assertIs(result.queue, queue)
        self.assertIsNone(result.trigger_id)
        self.assertEqual(result.decision.status.value, "unknown")


    def test_factory_verified_snapshot_collects_exact_quaon_attack_trigger(self):
        from duelmasters_ai.game.card_definition import (
            AbilityDefinition, AbilityKind, CardCatalog, CardDefinition,
            CardFaceDefinition,
        )
        from duelmasters_ai.game.state import (
            CardComposition, CardInstance, GameState, PlayerState,
            ZoneKind, ZoneState,
        )
        from duelmasters_ai.game.static_continuous_effects import ElementCharacteristics
        from duelmasters_ai.rules.ability_event_snapshot import snapshot_effective_abilities
        from duelmasters_ai.rules.attack_declaration import AttackDeclaration, AttackPhase
        from duelmasters_ai.rules.quaon_gerdo_attack_triggers import QUAON_GERDO_ATTACK_TEXT

        composition_id = "quaon-composition"
        event_id = "attack-event-1"
        ability_id = "quaon-attack"
        component_ids = ("part-1", "part-2", "part-3", "part-4")
        state = GameState(
            players=(PlayerState("p1"), PlayerState("p2")),
            zones=(
                ZoneState(
                    "battle",
                    tuple(
                        CardInstance(
                            instance_id,
                            ("dm26rp4-SEC001", "dm26rp4-SEC002", "dm26rp4-SEC003", "dm26rp4-SEC004")[index - 1],
                            "p1",
                            tapped=True,
                        )
                        for index, instance_id in enumerate(component_ids, start=1)
                    ),
                    "p1",
                    ZoneKind.BATTLE,
                ),
            ),
            active_player_id="p1",
            compositions=(
                CardComposition(
                    composition_id=composition_id,
                    structure_kind="dimension_super_creature",
                    component_instance_ids=component_ids,
                    effective_face_id="combined",
                    controller_id="p1",
                ),
            ),
        )
        face = CardFaceDefinition(
            face_id="combined",
            name="境界主クゥオーン・ゲルド",
            card_types=("クリーチャー",),
            civilizations=("闇",),
            printed_text=QUAON_GERDO_ATTACK_TEXT,
        )
        catalog = CardCatalog((
            CardDefinition(
                card_definition_id="dm26rp4-quaon-gerdo-combined",
                faces=(face,),
                abilities=(
                    AbilityDefinition(
                        ability_id=ability_id,
                        source_face_id="combined",
                        kind=AbilityKind.TRIGGERED,
                        printed_text=QUAON_GERDO_ATTACK_TEXT,
                    ),
                ),
            ),
        ))
        snapshot_result = snapshot_effective_abilities(
            subject_instance_id=composition_id,
            event_id=event_id,
            base_ability_ids=frozenset({ability_id}),
            element=ElementCharacteristics(
                composition_id, "battle", frozenset({"闇"}),
                frozenset({"クリーチャー"}),
            ),
            effects=(),
            source_zones={},
            modifiers=(),
        )
        self.assertEqual(snapshot_result.decision.status.value, "legal")
        self.assertTrue(snapshot_result.snapshot.is_verified())

        result = collect_quaon_gerdo_attack_trigger_from_snapshot(
            state,
            AttackDeclaration(
                phase=AttackPhase.DECLARED,
                attacker_id=composition_id,
                target_id="p2",
                target_is_player=True,
            ),
            catalog=catalog,
            queue=TriggerQueue(),
            battle_zone_id="battle",
            attack_event_id=event_id,
            ability_snapshot=snapshot_result.snapshot,
        )
        self.assertEqual(result.decision.status.value, "legal")
        self.assertEqual(result.trigger_id, f"attack:{event_id}:{composition_id}:{ability_id}")
        self.assertEqual(len(result.queue.triggers), 1)
        self.assertEqual(result.queue.triggers[0].source_card_id, composition_id)


if __name__ == "__main__":
    unittest.main()

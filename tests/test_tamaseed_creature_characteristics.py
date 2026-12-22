import unittest

from duelmasters_ai.game.tamaseed_creature_characteristics import (
    BoardElementSnapshot,
    CREATURE,
    DARKNESS,
    TAMASEED,
    evaluate_jashin_teio_creature_condition,
    project_tamaseed_creature_characteristics,
    project_tamaseed_static_characteristics,
)
from duelmasters_ai.rules.status import DecisionStatus


class TamaseedCreatureCharacteristicsTests(unittest.TestCase):
    def board(self, count=1, *, controller="p1", zone="battle", include_source=True):
        items = []
        if include_source:
            items.append(BoardElementSnapshot(
                "jashin", "p1", "battle", frozenset({DARKNESS}),
                frozenset({TAMASEED, CREATURE}), True,
            ))
        for i in range(count - (1 if include_source else 0)):
            items.append(BoardElementSnapshot(
                f"other-{i}", controller, zone, frozenset({DARKNESS}),
                frozenset({CREATURE}), True,
            ))
        return tuple(items)

    def test_outside_battle_zone_always_has_both_types(self):
        for zone in ("graveyard", "hand", "deck", "mana", "shield"):
            with self.subTest(zone=zone):
                projected, decision = project_tamaseed_creature_characteristics(
                    instance_id="jashin", zone_id=zone, battle_zone_id="battle",
                    civilizations=frozenset({DARKNESS}),
                    printed_card_types=frozenset({TAMASEED, CREATURE}),
                )
                self.assertEqual(decision.status, DecisionStatus.LEGAL)
                self.assertEqual(projected.card_types, frozenset({TAMASEED, CREATURE}))

    def test_in_battle_zone_without_condition_is_tamaseed_only(self):
        projected, decision = project_tamaseed_creature_characteristics(
            instance_id="jashin", zone_id="battle", battle_zone_id="battle",
            civilizations=frozenset({DARKNESS}),
            printed_card_types=frozenset({TAMASEED, CREATURE}),
            creature_condition_met=False, condition_verified=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(projected.card_types, frozenset({TAMASEED}))

    def test_in_battle_zone_with_condition_has_both_types(self):
        projected, decision = project_tamaseed_creature_characteristics(
            instance_id="jashin", zone_id="battle", battle_zone_id="battle",
            civilizations=frozenset({DARKNESS}),
            printed_card_types=frozenset({TAMASEED, CREATURE}),
            creature_condition_met=True, condition_verified=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(projected.card_types, frozenset({TAMASEED, CREATURE}))

    def test_battle_zone_unknown_condition_fails_closed(self):
        projected, decision = project_tamaseed_creature_characteristics(
            instance_id="jashin", zone_id="battle", battle_zone_id="battle",
            civilizations=frozenset({DARKNESS}),
            printed_card_types=frozenset({TAMASEED, CREATURE}),
        )
        self.assertIsNone(projected)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)

    def test_non_tamaseed_creature_input_is_rejected(self):
        projected, decision = project_tamaseed_creature_characteristics(
            instance_id="ordinary", zone_id="battle", battle_zone_id="battle",
            civilizations=frozenset({DARKNESS}),
            printed_card_types=frozenset({CREATURE}),
            creature_condition_met=True, condition_verified=True,
        )
        self.assertIsNone(projected)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)

    def test_effect_applicability_uses_current_tamaseed_creature_type(self):
        effect = StaticContinuousEffect(
            effect_id="creature-only",
            source_instance_id="source",
            source_zone_id="battle",
            affected_zone_id="battle",
            required_card_types=frozenset({CREATURE}),
        )
        common = dict(
            instance_id="jashin", zone_id="battle", battle_zone_id="battle",
            civilizations=frozenset({DARKNESS}),
            printed_card_types=frozenset({TAMASEED, CREATURE}),
            base_power=1000, base_ability_ids=frozenset(),
            effects=(effect,), source_zones={"source": "battle"},
            power_modifiers=(PowerModifier("creature-only", 500),),
            ability_modifiers=(AbilityModifier("creature-only"),),
            condition_verified=True,
        )
        not_creature, decision = project_tamaseed_static_characteristics(
            **common, creature_condition_met=False,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(not_creature.power.effective_power, 1000)
        self.assertEqual(not_creature.applied_effect_ids, ())

        creature, decision = project_tamaseed_static_characteristics(
            **common, creature_condition_met=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(creature.power.effective_power, 1500)
        self.assertEqual(creature.applied_effect_ids, ("creature-only",))

    def test_unverified_tamaseed_condition_blocks_static_projection(self):
        projection, decision = project_tamaseed_static_characteristics(
            instance_id="jashin", zone_id="battle", battle_zone_id="battle",
            civilizations=frozenset({DARKNESS}),
            printed_card_types=frozenset({TAMASEED, CREATURE}),
            base_power=1000, base_ability_ids=frozenset(),
            effects=(), source_zones={}, power_modifiers=(),
            ability_modifiers=(),
        )
        self.assertIsNone(projection)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)

    def test_jashin_condition_counts_four_owned_dark_elements(self):
        result, decision = evaluate_jashin_teio_creature_condition(
            source_instance_id="jashin", controller_id="p1",
            battle_zone_id="battle", board_elements=self.board(4),
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertTrue(result.creature_condition_met)
        self.assertEqual(len(result.qualifying_element_ids), 4)

    def test_jashin_condition_counts_three_as_not_met(self):
        result, decision = evaluate_jashin_teio_creature_condition(
            source_instance_id="jashin", controller_id="p1",
            battle_zone_id="battle", board_elements=self.board(3),
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertFalse(result.creature_condition_met)

    def test_both_types_on_one_permanent_count_as_one_element(self):
        board = (
            BoardElementSnapshot(
                "jashin", "p1", "battle", frozenset({DARKNESS}),
                frozenset({TAMASEED, CREATURE}), True,
            ),
            BoardElementSnapshot(
                "other", "p1", "battle", frozenset({DARKNESS}),
                frozenset({TAMASEED, CREATURE}), True,
            ),
            BoardElementSnapshot(
                "third", "p1", "battle", frozenset({DARKNESS}),
                frozenset({CREATURE}), True,
            ),
        )
        result, decision = evaluate_jashin_teio_creature_condition(
            source_instance_id="jashin", controller_id="p1",
            battle_zone_id="battle", board_elements=board,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertFalse(result.creature_condition_met)
        self.assertEqual(len(result.qualifying_element_ids), 3)

    def test_opponent_and_non_battle_zone_elements_do_not_count(self):
        board = (
            BoardElementSnapshot(
                "jashin", "p1", "battle", frozenset({DARKNESS}),
                frozenset({TAMASEED, CREATURE}), True,
            ),
            BoardElementSnapshot(
                "own-hand", "p1", "hand", frozenset({DARKNESS}),
                frozenset({CREATURE}), True,
            ),
            BoardElementSnapshot(
                "opp-1", "p2", "battle", frozenset({DARKNESS}),
                frozenset({CREATURE}), True,
            ),
            BoardElementSnapshot(
                "light", "p1", "battle", frozenset({"光"}),
                frozenset({CREATURE}), True,
            ),
            BoardElementSnapshot(
                "own-dark", "p1", "battle", frozenset({DARKNESS}),
                frozenset({CREATURE}), True,
            ),
        )
        result, decision = evaluate_jashin_teio_creature_condition(
            source_instance_id="jashin", controller_id="p1",
            battle_zone_id="battle", board_elements=board,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertFalse(result.creature_condition_met)
        self.assertEqual(result.qualifying_element_ids, ("jashin", "own-dark"))

    def test_unverified_or_duplicate_board_data_fails_closed(self):
        unknown = (
            BoardElementSnapshot(
                "jashin", "p1", "battle", frozenset({DARKNESS}),
                frozenset({TAMASEED, CREATURE}), True,
            ),
            BoardElementSnapshot(
                "x", "p1", "battle", frozenset({DARKNESS}),
                frozenset({CREATURE}), False,
            ),
        )
        duplicate = unknown[:1] + unknown[:1]
        for board in (unknown, duplicate):
            result, decision = evaluate_jashin_teio_creature_condition(
                source_instance_id="jashin", controller_id="p1",
                battle_zone_id="battle", board_elements=board,
            )
            self.assertIsNone(result)
            self.assertEqual(decision.status, DecisionStatus.UNKNOWN)


if __name__ == "__main__":
    unittest.main()

from duelmasters_ai.game.static_continuous_effects import (
    AbilityModifier, PowerModifier, StaticContinuousEffect,
)

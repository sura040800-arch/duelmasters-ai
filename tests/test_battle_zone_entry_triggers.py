import unittest

from duelmasters_ai.game.card_definition import AbilityDefinition, AbilityKind, CardDefinition, CardFaceDefinition
from duelmasters_ai.rules.status import DecisionStatus
from duelmasters_ai.rules.triggers import IconAbilitySnapshot, TriggerQueue
from duelmasters_ai.rules.battle_zone_entry_triggers import (
    BattleZoneEntryEvent,
    BattleZoneEntryTriggerCandidate,
    collect_battle_zone_entry_triggers,
    discover_effective_face_triggered_abilities,
)


class BattleZoneEntryTriggerTests(unittest.TestCase):
    def ability(self, kind=AbilityKind.TRIGGERED):
        return AbilityDefinition("ability-1", "face-1", kind, "出た時、カードを1枚引く。")

    def candidate(self, **overrides):
        values = dict(
            ability=self.ability(),
            source_card_instance_id="source-1",
            controller_id="p1",
            source_in_battle_zone_after_event=True,
            ability_active_after_entry=True,
            trigger_condition_verified=True,
            trigger_condition_matched=True,
        )
        values.update(overrides)
        return BattleZoneEntryTriggerCandidate(**values)

    def event(self, **overrides):
        values = dict(
            event_id="entry-1",
            entered_card_instance_ids=("entered-1",),
            battle_zone_id="battle",
            movement_verified=True,
        )
        values.update(overrides)
        return BattleZoneEntryEvent(**values)

    def collect(self, candidates, **kwargs):
        return collect_battle_zone_entry_triggers(
            queue=kwargs.get("queue", TriggerQueue()),
            event=kwargs.get("event", self.event()),
            candidates=candidates,
            candidate_scan_complete=kwargs.get("scan_complete", True),
        )

    def test_discovery_reads_triggered_abilities_from_effective_face_only(self):
        definition = CardDefinition(
            "dimension-card",
            (
                CardFaceDefinition("spell-face", "Dimension Spell", ("呪文",), printed_text="唱える。"),
                CardFaceDefinition("combined-face", "Quaon Gerdo", ("クリーチャー",), printed_text="出た時、カードを1枚引く。"),
            ),
            (
                AbilityDefinition("spell-ability", "spell-face", AbilityKind.TRIGGERED, "唱えた時、カードを1枚引く。"),
                AbilityDefinition("combined-ability", "combined-face", AbilityKind.TRIGGERED, "出た時、カードを1枚引く。"),
                AbilityDefinition("combined-static", "combined-face", AbilityKind.STATIC, "このクリーチャーはブロックされない。"),
            ),
            is_twin_pact=True,
        )
        result = discover_effective_face_triggered_abilities(card_definition=definition, effective_face_id="combined-face")
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(tuple(x.ability_id for x in result.abilities), ("combined-ability",))

    def test_discovery_rejects_unknown_effective_face(self):
        definition = CardDefinition("dimension-card", (CardFaceDefinition("spell-face", "Dimension Spell", ("呪文",)),), ())
        result = discover_effective_face_triggered_abilities(card_definition=definition, effective_face_id="missing-face")
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.abilities, ())

    def test_verified_matching_candidate_is_queued(self):
        result = self.collect((self.candidate(),))
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(len(result.added_trigger_ids), 1)
        self.assertEqual(result.queue.triggers[0].source_card_id, "source-1")

    def test_all_matching_candidates_are_queued_in_supplied_scan_order(self):
        second = self.candidate(
            ability=AbilityDefinition("ability-2", "face-2", AbilityKind.TRIGGERED, "出た時、カードを1枚引く。"),
            source_card_instance_id="source-2",
            controller_id="p2",
        )
        result = self.collect((self.candidate(), second))
        self.assertEqual(len(result.added_trigger_ids), 2)
        self.assertEqual(len(result.queue.triggers), 2)

    def test_candidate_not_matching_condition_is_not_queued(self):
        result = self.collect((self.candidate(trigger_condition_matched=False),))
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.queue.triggers, ())

    def test_suppressed_or_out_of_zone_source_is_not_queued(self):
        for changes in (
            {"source_in_battle_zone_after_event": False},
            {"ability_active_after_entry": False},
        ):
            with self.subTest(changes=changes):
                result = self.collect((self.candidate(**changes),))
                self.assertEqual(result.queue.triggers, ())

    def test_incomplete_scan_or_unverified_event_fails_closed(self):
        for kwargs in (
            {"scan_complete": False},
            {"event": self.event(movement_verified=False)},
        ):
            with self.subTest(kwargs=kwargs):
                result = self.collect((self.candidate(),), **kwargs)
                self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
                self.assertEqual(result.queue.triggers, ())

    def test_condition_must_be_verified_even_if_reported_not_matching(self):
        result = self.collect((self.candidate(trigger_condition_verified=False),))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)

    def test_non_triggered_ability_is_rejected(self):
        result = self.collect((self.candidate(ability=self.ability(AbilityKind.STATIC)),))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)


    def test_icon_ability_content_is_snapshotted_at_trigger_time(self):
        icon = IconAbilitySnapshot("icon-a", "icon-source", "カードを1枚引く。")
        result = self.collect((self.candidate(
            icon_abilities_required=True,
            icon_abilities_verified=True,
            icon_ability_snapshots=(icon,),
        ),))
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.queue.triggers[0].icon_ability_snapshots, (icon,))

    def test_required_but_unverified_icon_abilities_fail_closed(self):
        result = self.collect((self.candidate(
            icon_abilities_required=True,
            icon_abilities_verified=False,
        ),))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.queue.triggers, ())

    def test_required_icon_abilities_cannot_be_empty(self):
        result = self.collect((self.candidate(
            icon_abilities_required=True,
            icon_abilities_verified=True,
            icon_ability_snapshots=(),
        ),))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.queue.triggers, ())

    def test_icon_snapshot_survives_trigger_declaration_and_resolution(self):
        icon = IconAbilitySnapshot("icon-a", "icon-source", "カードを1枚引く。")
        result = self.collect((self.candidate(
            icon_abilities_required=True,
            icon_abilities_verified=True,
            icon_ability_snapshots=(icon,),
        ),))
        trigger_id = result.added_trigger_ids[0]
        queue, decision = result.queue.declare(trigger_id, declaring_player_id="p1")
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(queue.triggers[0].icon_ability_snapshots, (icon,))
        queue, decision = queue.mark_resolved(trigger_id)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(queue.triggers[0].icon_ability_snapshots, (icon,))

    def test_composed_element_ability_uses_one_effective_source_identity(self):
        candidate = self.candidate(
            source_card_instance_id="component-a",
            ability=AbilityDefinition("ability-1", "quaon-gerdo-combined", AbilityKind.TRIGGERED, "出た時、カードを1枚引く。"),
            source_element_id="quaon-composition-1",
            source_element_face_id="quaon-gerdo-combined",
            source_element_identity_verified=True,
        )
        event = self.event(entered_card_instance_ids=(
            "component-a", "component-b", "component-c", "component-d",
        ))
        result = self.collect((candidate,), event=event)
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(len(result.added_trigger_ids), 1)
        self.assertEqual(
            result.queue.triggers[0].source_card_id,
            "quaon-composition-1",
        )
        self.assertIn(":quaon-composition-1:ability-1", result.added_trigger_ids[0])

    def test_same_composed_ability_cannot_be_queued_once_per_component(self):
        candidates = tuple(
            self.candidate(
                source_card_instance_id=component_id,
                ability=AbilityDefinition("ability-1", "quaon-gerdo-combined", AbilityKind.TRIGGERED, "出た時、カードを1枚引く。"),
                source_element_id="quaon-composition-1",
                source_element_face_id="quaon-gerdo-combined",
                source_element_identity_verified=True,
            )
            for component_id in ("component-a", "component-b", "component-c", "component-d")
        )
        event = self.event(entered_card_instance_ids=(
            "component-a", "component-b", "component-c", "component-d",
        ))
        result = self.collect(candidates, event=event)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.queue.triggers, ())

    def test_composed_source_requires_verified_identity_and_effective_face(self):
        base = dict(
            ability=AbilityDefinition("ability-1", "quaon-gerdo-combined", AbilityKind.TRIGGERED, "出た時、カードを1枚引く。"),
            source_card_instance_id="component-a",
            source_element_id="quaon-composition-1",
            source_element_face_id="quaon-gerdo-combined",
        )
        for changes in (
            {"source_element_identity_verified": False},
            {"source_element_face_id": "dimension-spell-face", "source_element_identity_verified": True},
        ):
            candidate = self.candidate(**{**base, **changes})
            result = self.collect((candidate,))
            self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
            self.assertEqual(result.queue.triggers, ())

    def test_duplicate_candidate_does_not_partially_mutate_queue(self):
        candidate = self.candidate()
        result = self.collect((candidate, candidate))
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.queue.triggers, ())


if __name__ == "__main__":
    unittest.main()

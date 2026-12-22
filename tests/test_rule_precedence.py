import unittest

from duelmasters_ai.rules import (
    DecisionStatus,
    InstructionPart,
    PrecedenceFacts,
    condition_was_attempted,
    evaluate_event_precedence,
    evaluate_instruction_parts,
)


class RulePrecedenceTests(unittest.TestCase):
    def facts(self, **kwargs):
        base = dict(
            event_id="event-1",
            facts_verified=True,
            card_effect_allows=True,
            rule_allows=True,
            can_effect_applies=False,
            cannot_effect_applies=False,
        )
        base.update(kwargs)
        return PrecedenceFacts(**base)

    def test_source_tracks_current_official_rules_version(self):
        from duelmasters_ai.rules.rule_precedence import SOURCE
        self.assertIn("Ver.1.55", SOURCE)

    def test_cannot_effect_beats_can_effect(self):
        decision = evaluate_event_precedence(self.facts(
            can_effect_applies=True, cannot_effect_applies=True,
        ))
        self.assertEqual(decision.status, DecisionStatus.ILLEGAL)

    def test_ignore_cannot_effect_removes_that_prohibition(self):
        decision = evaluate_event_precedence(self.facts(
            cannot_effect_applies=True, ignore_cannot_effects=True,
            rule_allows=True,
        ))
        self.assertEqual(decision.status, DecisionStatus.LEGAL)

    def test_card_effect_can_override_cannot_rule_for_exact_event(self):
        decision = evaluate_event_precedence(self.facts(
            rule_allows=False, card_effect_allows=True,
            card_effect_overrides_rule=True,
        ))
        self.assertEqual(decision.status, DecisionStatus.LEGAL)

    def test_unverified_facts_fail_closed(self):
        decision = evaluate_event_precedence(self.facts(facts_verified=False))
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)

    def test_partial_instruction_executes_every_possible_part(self):
        decision, plan = evaluate_instruction_parts((
            InstructionPart("draw", True, True),
            InstructionPart("destroy", False, True),
            InstructionPart("add-mana", True, True),
        ))
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(plan, ("draw", "add-mana"))

    def test_unverified_instruction_part_blocks_whole_plan(self):
        decision, plan = evaluate_instruction_parts((
            InstructionPart("draw", True, True),
            InstructionPart("unknown", None, False),
        ))
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(plan, ())

    def test_attempted_condition_counts_even_if_action_fails(self):
        decision = condition_was_attempted(
            attempt_verified=True, outcome_succeeded=False,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)

    def test_unverified_attempt_is_unknown(self):
        decision = condition_was_attempted(
            attempt_verified=False, outcome_succeeded=None,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)


if __name__ == "__main__":
    unittest.main()

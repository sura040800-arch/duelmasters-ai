import unittest
from duelmasters_ai.rules import DecisionStatus, EffectResolutionScope, NestedActionKind, ResolutionPhase

class EffectResolutionScopeTests(unittest.TestCase):
    def test_replacement_is_allowed_during_effect_resolution(self):
        scope = EffectResolutionScope("effect-1")
        self.assertEqual(scope.authorize_nested_action(NestedActionKind.REPLACEMENT).status, DecisionStatus.LEGAL)

    def test_uninstructed_effect_cannot_interrupt(self):
        scope = EffectResolutionScope("effect-1")
        self.assertEqual(scope.authorize_nested_action(NestedActionKind.OTHER_EFFECT).status, DecisionStatus.ILLEGAL)

    def test_explicitly_instructed_effect_is_allowed(self):
        scope = EffectResolutionScope("effect-1")
        self.assertEqual(scope.authorize_nested_action(NestedActionKind.OTHER_EFFECT, explicitly_instructed=True).status, DecisionStatus.LEGAL)

    def test_effect_generated_battle_keeps_parent_effect_open(self):
        scope = EffectResolutionScope("effect-1")
        decision, scope = scope.begin_effect_generated_battle("battle-1")
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(scope.phase, ResolutionPhase.BATTLE_ACTIVE)
        self.assertEqual(scope.effect_id, "effect-1")

    def test_battle_trigger_is_available_immediately_only_in_effect_generated_battle(self):
        scope = EffectResolutionScope("effect-1")
        _, scope = scope.begin_effect_generated_battle("battle-1")
        self.assertEqual(scope.authorize_nested_action(NestedActionKind.BATTLE_TRIGGER).status, DecisionStatus.LEGAL)

    def test_parent_effect_resumes_only_after_battle_triggers_and_battle_finish(self):
        scope = EffectResolutionScope("effect-1")
        _, scope = scope.begin_effect_generated_battle("battle-1")
        _, scope = scope.begin_battle_triggers(detection_complete=True)
        decision, scope = scope.finish_battle_triggers(all_resolved=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        decision, scope = scope.finish_battle(battle_complete=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(scope.phase, ResolutionPhase.EFFECT_ACTIVE)
        self.assertEqual(scope.finish_effect(effect_complete=True)[0].status, DecisionStatus.LEGAL)

    def test_unknown_battle_trigger_detection_fails_closed(self):
        scope = EffectResolutionScope("effect-1")
        _, scope = scope.begin_effect_generated_battle("battle-1")
        decision, unchanged = scope.begin_battle_triggers(detection_complete=False)
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, scope)

if __name__ == "__main__":
    unittest.main()
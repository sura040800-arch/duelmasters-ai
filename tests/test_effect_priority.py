import unittest

from duelmasters_ai.rules.effect_priority import (
    EffectPriorityState,
    WaitingEffect,
    WaitingEffectKind,
)
from duelmasters_ai.rules.status import DecisionStatus


class EffectPriorityTests(unittest.TestCase):
    def _effect(self, effect_id, controller, kind=WaitingEffectKind.OTHER):
        return WaitingEffect(effect_id, controller, kind)

    def test_shield_triggers_are_prioritized_before_other_effects(self):
        state = EffectPriorityState("turn", "nonturn").enqueue(
            (
                self._effect("turn-other", "turn"),
                self._effect("nonturn-shield", "nonturn", WaitingEffectKind.SHIELD_TRIGGER),
                self._effect("turn-shield", "turn", WaitingEffectKind.SHIELD_TRIGGER),
            ),
            detection_complete=True,
        )[0]
        self.assertEqual(state.eligible_effect_ids(), ("turn-shield",))
        state, decision = state.begin_effect("turn-shield")
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        state, decision = state.complete_effect(resolution_complete=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(state.eligible_effect_ids(), ("nonturn-shield",))

    def test_turn_player_effects_are_prioritized_after_shield_triggers(self):
        state, _ = EffectPriorityState("turn", "nonturn").enqueue(
            (
                self._effect("nonturn-other", "nonturn"),
                self._effect("turn-other-a", "turn"),
                self._effect("turn-other-b", "turn"),
            ),
            detection_complete=True,
        )
        self.assertEqual(
            set(state.eligible_effect_ids()), {"turn-other-a", "turn-other-b"}
        )

    def test_nonturn_resolution_finishes_before_new_turn_player_effect(self):
        state, _ = EffectPriorityState("turn", "nonturn").enqueue(
            (self._effect("nonturn-first", "nonturn"),),
            detection_complete=True,
        )
        state, _ = state.begin_effect("nonturn-first")
        state, decision = state.enqueue(
            (self._effect("turn-arrived", "turn"),),
            detection_complete=True,
        )
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(state.eligible_effect_ids(), ())
        state, decision = state.complete_effect(resolution_complete=True)
        self.assertEqual(decision.status, DecisionStatus.LEGAL)
        self.assertEqual(state.eligible_effect_ids(), ("turn-arrived",))

    def test_effect_cannot_be_interrupted(self):
        state, _ = EffectPriorityState("turn", "nonturn").enqueue(
            (
                self._effect("turn-first", "turn"),
                self._effect("turn-second", "turn"),
            ),
            detection_complete=True,
        )
        state, _ = state.begin_effect("turn-first")
        unchanged, decision = state.begin_effect("turn-second")
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(unchanged, state)

    def test_unknown_or_duplicate_waiting_effect_fails_closed(self):
        original = EffectPriorityState("turn", "nonturn")
        malformed, decision = original.enqueue(
            (WaitingEffect("bad", "turn", "unknown"),),
            detection_complete=True,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(malformed, original)
        duplicate, decision = original.enqueue(
            (
                self._effect("same", "turn"),
                self._effect("same", "nonturn"),
            ),
            detection_complete=True,
        )
        self.assertEqual(decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(duplicate, original)


if __name__ == "__main__":
    unittest.main()

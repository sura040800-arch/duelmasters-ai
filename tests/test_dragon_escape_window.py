import unittest

from duelmasters_ai.game import (
    AbilityDefinition, AbilityKind, CardCatalog, CardDefinition,
    CardFaceDefinition, CardInstance, GameState, PlayerState, ZoneState,
)
from duelmasters_ai.rules.dragon_escape_window import resolve_dragon_escape_in_window
from duelmasters_ai.rules.replacement_effects import ReplacementEvent, ReplacementWindow
from duelmasters_ai.rules.status import DecisionStatus
from duelmasters_ai.rules.replacement_effects import ReplacementCandidate


class DragonEscapeWindowTests(unittest.TestCase):
    def setUp(self):
        self.definition = CardDefinition(
            "dh",
            (
                CardFaceDefinition("creature", "龍回避クリーチャー", ("クリーチャー",), cost=8),
                CardFaceDefinition("fortress", "龍回避フォートレス", ("フォートレス",), cost=4),
            ),
            (AbilityDefinition("escape", "creature", AbilityKind.TRIGGERED,
                               "龍回避：このクリーチャーが離れる時、かわりにフォートレス側に裏返す。"),),
        )
        self.catalog = CardCatalog((self.definition,))
        self.card = CardInstance("dh-1", "dh", "p1", current_face_id="creature")
        self.state = GameState(
            (PlayerState("p1"), PlayerState("p2")),
            (ZoneState("battle", (self.card,), "p1"),),
            "p1",
        )
        self.window = ReplacementWindow(
            "p1", "p2", ReplacementEvent("leave-1", "dh-1", "Dragheart Creature would leave"),
            (ReplacementCandidate("dragon-escape", "p1", "dh-1", "公式カードテキストと条件確認済み"),),
        )

    def run_window(self, window=None, **kwargs):
        args = dict(
            replacement_window=window or self.window,
            replacement_id="dragon-escape",
            card_catalog=self.catalog,
            card_instance_id="dh-1",
            battle_zone_id="battle",
            target_face_id="fortress",
            dragon_escape_ability_id="escape",
            would_leave_event_verified=True,
            dragon_escape_condition_verified=True,
        )
        args.update(kwargs)
        return resolve_dragon_escape_in_window(self.state, **args)

    def test_selected_window_candidate_and_state_change_commit_together(self):
        result = self.run_window()
        self.assertEqual(result.decision.status, DecisionStatus.LEGAL)
        self.assertEqual(result.replacement_window.event.applied_replacement_id, "dragon-escape")
        self.assertEqual(result.game_state.zones[0].cards[0].current_face_id, "fortress")

    def test_candidate_blocked_by_turn_player_priority(self):
        window = ReplacementWindow(
            "p1", "p2", self.window.event,
            (
                ReplacementCandidate("other-active", "p1", "other-card", "verified"),
                ReplacementCandidate("dragon-escape", "p2", "dh-1", "verified"),
            ),
        )
        result = self.run_window(window=window)
        self.assertEqual(result.decision.status, DecisionStatus.ILLEGAL)
        self.assertEqual(result.game_state, self.state)
        self.assertEqual(result.replacement_window, window)

    def test_wrong_event_subject_fails_closed(self):
        window = ReplacementWindow(
            "p1", "p2", ReplacementEvent("leave-2", "other-card", "another card leaves"),
            self.window.candidates,
        )
        result = self.run_window(window=window)
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.replacement_window, window)

    def test_failed_face_transition_does_not_commit_window(self):
        result = self.run_window(target_face_id="missing")
        self.assertEqual(result.decision.status, DecisionStatus.UNKNOWN)
        self.assertEqual(result.replacement_window, self.window)
        self.assertEqual(result.game_state, self.state)


if __name__ == "__main__":
    unittest.main()

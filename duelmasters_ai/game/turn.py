"""Turn-step sequence from official comprehensive rules 500.1.

This module models only the six ordered steps. It does not implement each
step's effects, attack substeps, pending-effect ordering, or draw behavior.
Advancement is explicit and requires the caller to assert that the current
step has no pending effects and the turn player has no further action.
"""

from dataclasses import dataclass
from enum import Enum

from duelmasters_ai.rules import DecisionStatus, RuleDecision


class TurnStep(str, Enum):
    TURN_START = "turn_start"
    DRAW = "draw"
    MANA_CHARGE = "mana_charge"
    MAIN = "main"
    ATTACK = "attack"
    TURN_END = "turn_end"


TURN_STEP_ORDER: tuple[TurnStep, ...] = (
    TurnStep.TURN_START,
    TurnStep.DRAW,
    TurnStep.MANA_CHARGE,
    TurnStep.MAIN,
    TurnStep.ATTACK,
    TurnStep.TURN_END,
)


@dataclass(frozen=True)
class TurnCursor:
    turn_number: int
    active_player_id: str
    step: TurnStep = TurnStep.TURN_START

    def __post_init__(self) -> None:
        if self.turn_number < 1:
            raise ValueError("turn_number は 1 以上である必要があります")
        if not self.active_player_id.strip():
            raise ValueError("active_player_id は空にできません")

    def advance(
        self,
        *,
        no_pending_effects: bool,
        turn_player_has_no_more_actions: bool,
        next_active_player_id: str | None = None,
        extra_turn_granted: bool = False,
    ) -> tuple["TurnCursor | None", RuleDecision]:
        """Advance one step only when the caller confirms rule 500.2 conditions.

        The caller must derive these flags from a fully implemented rules
        engine; this method does not decide whether effects or actions remain.
        """
        if not no_pending_effects or not turn_player_has_no_more_actions:
            return None, RuleDecision(
                DecisionStatus.UNKNOWN,
                "現在のステップを終了できることが確認されていません",
                "総合ゲームルール Ver.1.54 500.2",
            )

        index = TURN_STEP_ORDER.index(self.step)
        if self.step is TurnStep.TURN_END:
            if extra_turn_granted:
                if next_active_player_id not in (None, self.active_player_id):
                    return None, RuleDecision(DecisionStatus.UNKNOWN,
                        '追加ターンがある場合、次のターンのプレイヤーは現在のターン・プレイヤーです',
                        '総合ゲームルール Ver.1.54 500.5')
                next_player = self.active_player_id
            else:
                if not next_active_player_id or not next_active_player_id.strip():
                    return None, RuleDecision(DecisionStatus.UNKNOWN,
                        '通常のターン終了後に移る次のプレイヤーが特定されていません',
                        '総合ゲームルール Ver.1.54 512.1')
                if next_active_player_id == self.active_player_id:
                    return None, RuleDecision(DecisionStatus.ILLEGAL,
                        '通常のターン終了後は相手プレイヤーへターンを渡す必要があります',
                        '総合ゲームルール Ver.1.54 512.1')
                next_player = next_active_player_id
        else:
            if extra_turn_granted:
                return None, RuleDecision(DecisionStatus.UNKNOWN,
                    '追加ターンの指定はターン終了ステップからのみ受け付けます',
                    '総合ゲームルール Ver.1.54 500.5')
            if next_active_player_id is not None:
                return None, RuleDecision(DecisionStatus.UNKNOWN,
                    'ターン終了以外のステップでは次のプレイヤーを指定できません',
                    '総合ゲームルール Ver.1.54 500.1')
            next_player = self.active_player_id
        if index < len(TURN_STEP_ORDER) - 1:
            next_cursor = TurnCursor(
                turn_number=self.turn_number,
                active_player_id=self.active_player_id,
                step=TURN_STEP_ORDER[index + 1],
            )
        else:
            next_cursor = TurnCursor(
                turn_number=self.turn_number + 1,
                active_player_id=next_player,
                step=TurnStep.TURN_START,
            )

        return next_cursor, RuleDecision(
            DecisionStatus.LEGAL,
            "ステップ順に従ったカーソル移動",
            "総合ゲームルール Ver.1.54 500.1-500.2",
        )

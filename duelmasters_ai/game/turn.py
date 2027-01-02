"""Turn-step sequence from official comprehensive rules 500.1.

This module models only the six ordered steps. It does not implement each
step's effects, attack substeps, pending-effect ordering, or draw behavior.
Advancement is explicit and requires strictly typed acknowledgements that
the current step has no pending effects and the turn player has no further
action. These acknowledgements are sequencing inputs only, not trusted
provenance and never authorize live GameState legality or mutation.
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
        if type(self.turn_number) is not int or self.turn_number < 1:
            raise ValueError("turn_number は1以上の整数である必要があります")
        if not isinstance(self.active_player_id, str) or not self.active_player_id.strip():
            raise ValueError("active_player_id は空でない文字列である必要があります")
        if not isinstance(self.step, TurnStep):
            raise ValueError("step はTurnStepである必要があります")

    def advance(
        self,
        *,
        no_pending_effects: bool,
        turn_player_has_no_more_actions: bool,
        next_active_player_id: str | None = None,
        extra_turn_granted: bool = False,
    ) -> tuple["TurnCursor | None", RuleDecision]:
        """Advance one local cursor step after strict sequencing acknowledgements.

        The acknowledgements are not authoritative rule evidence. A production
        caller must independently require the integration-owned, state-bound
        evidence issuer before any live GameState transition.
        """
        if (
            type(no_pending_effects) is not bool
            or no_pending_effects is not True
            or type(turn_player_has_no_more_actions) is not bool
            or turn_player_has_no_more_actions is not True
            or type(extra_turn_granted) is not bool
            or (
                next_active_player_id is not None
                and not isinstance(next_active_player_id, str)
            )
        ):
            return None, RuleDecision(
                DecisionStatus.UNKNOWN,
                "ステップ終了条件またはターン遷移入力の型・確認が不正です",
                "総合ゲームルール Ver.1.55 500.1-500.2",
            )

        index = TURN_STEP_ORDER.index(self.step)
        if self.step is TurnStep.TURN_END:
            if extra_turn_granted:
                if next_active_player_id not in (None, self.active_player_id):
                    return None, RuleDecision(
                        DecisionStatus.UNKNOWN,
                        "追加ターンがある場合、次のターンのプレイヤーは現在のターン・プレイヤーです",
                        "総合ゲームルール Ver.1.55 500.5",
                    )
                next_player = self.active_player_id
            else:
                if next_active_player_id is None or not next_active_player_id.strip():
                    return None, RuleDecision(
                        DecisionStatus.UNKNOWN,
                        "通常のターン終了後に移る次のプレイヤーが特定されていません",
                        "総合ゲームルール Ver.1.55 512.1",
                    )
                if next_active_player_id == self.active_player_id:
                    return None, RuleDecision(
                        DecisionStatus.ILLEGAL,
                        "通常のターン終了後は相手プレイヤーへターンを渡す必要があります",
                        "総合ゲームルール Ver.1.55 512.1",
                    )
                next_player = next_active_player_id
        else:
            if extra_turn_granted:
                return None, RuleDecision(
                    DecisionStatus.UNKNOWN,
                    "追加ターンの指定はターン終了ステップからのみ受け付けます",
                    "総合ゲームルール Ver.1.55 500.5",
                )
            if next_active_player_id is not None:
                return None, RuleDecision(
                    DecisionStatus.UNKNOWN,
                    "ターン終了以外のステップでは次のプレイヤーを指定できません",
                    "総合ゲームルール Ver.1.55 500.1",
                )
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
            "総合ゲームルール Ver.1.55 500.1-500.2",
        )

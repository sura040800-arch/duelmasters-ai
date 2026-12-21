"""Advance the turn cursor only after the integrated turn-start procedure ends."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from duelmasters_ai.game.turn import TurnCursor

from .status import DecisionStatus, RuleDecision
from .turn_start_flow import TurnStartPhase
from .turn_start_session import TurnStartSession


@dataclass(frozen=True)
class TurnStartAdvanceResult:
    decision: RuleDecision
    turn: TurnCursor


def advance_after_turn_start(
    session: TurnStartSession, turn: TurnCursor
) -> TurnStartAdvanceResult:
    from duelmasters_ai.game.state import GameState
    from duelmasters_ai.game.turn import TurnCursor, TurnStep

    source = "総合ゲームルール Ver.1.55 500.1-500.2, 501.1-501.2"

    def stop(status: DecisionStatus, reason: str) -> TurnStartAdvanceResult:
        return TurnStartAdvanceResult(RuleDecision(status, reason, source), turn)

    if not isinstance(session, TurnStartSession):
        return stop(DecisionStatus.UNKNOWN, "ターン開始セッションの型を確認できません")
    if not isinstance(turn, TurnCursor):
        return stop(DecisionStatus.UNKNOWN, "ターンカーソルの型を確認できません")
    if (
        isinstance(turn.turn_number, bool)
        or not isinstance(turn.turn_number, int)
        or turn.turn_number < 1
        or not isinstance(turn.active_player_id, str)
        or not turn.active_player_id.strip()
        or not isinstance(turn.step, TurnStep)
    ):
        return stop(DecisionStatus.UNKNOWN, "ターンカーソルの内部情報が不正です")
    if not isinstance(session.game_state, GameState) or session.game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ターン開始セッションのゲーム状態が不正です")
    if not isinstance(session.flow, type(__import__(
        "duelmasters_ai.rules.turn_start_flow", fromlist=["TurnStartFlow"]
    ).TurnStartFlow())) or not session.flow._valid_state():
        return stop(DecisionStatus.UNKNOWN, "ターン開始フローの内部状態が不正です")
    if turn.step is not TurnStep.TURN_START:
        return stop(DecisionStatus.ILLEGAL, "ターン開始ステップではありません")
    if turn.active_player_id != session.game_state.active_player_id:
        return stop(DecisionStatus.UNKNOWN, "ターンカーソルとゲーム状態のプレイヤーが一致しません")
    if session.flow.phase is not TurnStartPhase.COMPLETE:
        return stop(DecisionStatus.UNKNOWN, "アンタップ・サイレントスキル・ターン開始時能力が全て完了していません")

    next_turn, decision = turn.advance(
        no_pending_effects=True,
        turn_player_has_no_more_actions=True,
    )
    if next_turn is None or next_turn.step is not TurnStep.DRAW:
        return stop(DecisionStatus.UNKNOWN, "ドローステップへの移行を確認できません")
    return TurnStartAdvanceResult(
        RuleDecision(DecisionStatus.LEGAL, "ターン開始処理の完了を確認し、ドローステップへ移行しました", source),
        next_turn,
    )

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
    from duelmasters_ai.game.turn import TurnStep

    source = "総合ゲームルール Ver.1.54 500.1-500.2, 501.1-501.2"
    if turn.step is not TurnStep.TURN_START:
        return TurnStartAdvanceResult(
            RuleDecision(DecisionStatus.ILLEGAL, "ターン開始ステップではありません", source), turn
        )
    if turn.active_player_id != session.game_state.active_player_id:
        return TurnStartAdvanceResult(
            RuleDecision(DecisionStatus.UNKNOWN, "ターンカーソルとゲーム状態のプレイヤーが一致しません", source), turn
        )
    if session.flow.phase is not TurnStartPhase.COMPLETE:
        return TurnStartAdvanceResult(
            RuleDecision(DecisionStatus.UNKNOWN, "アンタップ・サイレントスキル・ターン開始時能力が全て完了していません", source), turn
        )
    next_turn, decision = turn.advance(
        no_pending_effects=True,
        turn_player_has_no_more_actions=True,
    )
    if next_turn is None or next_turn.step is not TurnStep.DRAW:
        return TurnStartAdvanceResult(
            RuleDecision(DecisionStatus.UNKNOWN, "ドローステップへの移行を確認できません", source), turn
        )
    return TurnStartAdvanceResult(
        RuleDecision(DecisionStatus.LEGAL, "ターン開始処理の完了を確認し、ドローステップへ移行しました", source),
        next_turn,
    )

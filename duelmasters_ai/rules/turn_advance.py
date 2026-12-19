"""Atomic integration of turn cursor advancement with GameState.

The cursor and active-player field must never diverge after a successful
step transition. The caller still must provide verified end-of-step facts.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState
    from duelmasters_ai.game.turn import TurnCursor

from .status import DecisionStatus, RuleDecision


@dataclass(frozen=True)
class TurnAdvanceResult:
    decision: RuleDecision
    game_state: GameState
    cursor: TurnCursor


def advance_integrated_turn(
    game_state: GameState,
    cursor: TurnCursor,
    *,
    no_pending_effects: bool,
    turn_player_has_no_more_actions: bool,
    next_active_player_id: str | None = None,
    extra_turn_granted: bool = False,
) -> TurnAdvanceResult:
    """Advance turn and state together, or leave both unchanged."""
    from duelmasters_ai.game.state import GameState

    source = "総合ゲームルール Ver.1.54 500.1-500.2, 500.5, 512.1"

    def stop(status, reason):
        return TurnAdvanceResult(RuleDecision(status, reason, source), game_state, cursor)

    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")
    if cursor.active_player_id != game_state.active_player_id:
        return stop(DecisionStatus.UNKNOWN, "ターンカーソルとゲーム状態のターンプレイヤーが一致していません")
    if cursor.active_player_id not in {p.player_id for p in game_state.players}:
        return stop(DecisionStatus.UNKNOWN, "ターンプレイヤーがゲーム状態に存在しません")
    if next_active_player_id is not None and next_active_player_id not in {p.player_id for p in game_state.players}:
        return stop(DecisionStatus.UNKNOWN, "次のターンプレイヤーがゲーム状態に存在しません")

    next_cursor, decision = cursor.advance(
        no_pending_effects=no_pending_effects,
        turn_player_has_no_more_actions=turn_player_has_no_more_actions,
        next_active_player_id=next_active_player_id,
        extra_turn_granted=extra_turn_granted,
    )
    if not decision.may_execute or next_cursor is None:
        return TurnAdvanceResult(decision, game_state, cursor)

    updated = GameState(
        game_state.players,
        game_state.zones,
        next_cursor.active_player_id,
        game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ターン移行後のゲーム状態が不整合です")
    return TurnAdvanceResult(
        RuleDecision(DecisionStatus.LEGAL, "ターンカーソルとゲーム状態を同時に更新しました", source),
        updated,
        next_cursor,
    )

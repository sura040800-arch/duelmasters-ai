"""Turn-step-gated ordinary draw action.

Only the baseline draw is handled. Live movement requires trusted rule
provenance; caller booleans cannot authorize replacement, trigger, or movement.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState
    from duelmasters_ai.game.turn import TurnCursor

from .status import DecisionStatus, RuleDecision


@dataclass(frozen=True)
class DrawActionResult:
    decision: RuleDecision
    game_state: GameState
    cards_drawn: int = 0


def execute_normal_draw(
    game_state: GameState,
    turn: TurnCursor,
    *,
    player_id: str,
    deck_zone_id: str,
    hand_zone_id: str,
    top_card_instance_id: str | None,
    is_first_player: bool,
    is_first_turn: bool,
    replacement_and_prevention_checked: bool,
    draw_triggers_checked_and_resolved: bool,
) -> DrawActionResult:
    """Resolve the ordinary draw step, or the official first-player skip."""
    from duelmasters_ai.game.turn import TurnStep
    from duelmasters_ai.game.state import ZoneKind

    source = "総合ゲームルール Ver.1.55 500.1, 500.6, 502.1, 114.1-114.6a"

    def stop(status: DecisionStatus, reason: str) -> DrawActionResult:
        return DrawActionResult(RuleDecision(status, reason, source), game_state, 0)

    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")
    if turn.step is not TurnStep.DRAW:
        return stop(DecisionStatus.ILLEGAL, "ドローステップ以外では通常ドローを実行できません")
    if turn.active_player_id != game_state.active_player_id:
        return stop(DecisionStatus.UNKNOWN, "ターンカーソルとゲーム状態のターンプレイヤーが一致しません")
    if player_id != turn.active_player_id:
        return stop(DecisionStatus.ILLEGAL, "ターンプレイヤー以外は通常ドローを行えません")
    if is_first_player and is_first_turn:
        if top_card_instance_id is not None:
            return stop(DecisionStatus.UNKNOWN, "先攻第1ターンのドロー省略にカード指定が渡されています")
        return DrawActionResult(
            RuleDecision(DecisionStatus.LEGAL, "先攻プレイヤーの第1ターンはドローを行いません", source),
            game_state, 0,
        )

    # Deterministic structural/ownership checks precede the missing-evidence
    # gate. A known illegal zone owner must not be downgraded to UNKNOWN.
    if not all(isinstance(value, str) and value.strip()
               for value in (deck_zone_id, hand_zone_id)):
        return stop(DecisionStatus.UNKNOWN, "山札または手札ゾーンを特定できません")
    zones = {z.zone_id: z for z in game_state.zones}
    deck, hand = zones.get(deck_zone_id), zones.get(hand_zone_id)
    if deck is None or hand is None:
        return stop(DecisionStatus.UNKNOWN, "山札または手札ゾーンを特定できません")
    if deck.kind is not ZoneKind.DECK or hand.kind is not ZoneKind.HAND:
        return stop(DecisionStatus.UNKNOWN, "移動元が山札、移動先が手札であることを公式ゾーン種別で確認できません")
    if deck.owner_id != player_id or hand.owner_id != player_id:
        return stop(DecisionStatus.ILLEGAL, "自分の山札から自分の手札へのドローではありません")
    if deck_zone_id == hand_zone_id:
        return stop(DecisionStatus.UNKNOWN, "山札と手札のゾーン指定が同一です")

    # Ver.1.55 114.1-114.6a: caller booleans and caller-selected card IDs
    # are not rule provenance. No live draw mutation is allowed until the
    # shared audited evaluator/issuer verifies replacement, triggers, and move.
    return stop(DecisionStatus.UNKNOWN, "正規のドロー置換・誘発・移動認証が未接続です")

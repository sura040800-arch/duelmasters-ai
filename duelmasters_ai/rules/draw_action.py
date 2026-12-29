"""Turn-step-gated ordinary draw action.

Only the baseline draw is handled. The caller must provide a complete,
verified snapshot of replacement/prevention effects and confirm that all
draw-trigger processing required by the current rules has completed. The
module never guesses a deck's top card or a replacement destination.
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
    from dataclasses import replace
    from duelmasters_ai.game.turn import TurnStep
    from duelmasters_ai.game.state import ZoneKind
    from .status import RuleDecision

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
    # Ver.1.55 114.1-114.6a: caller booleans are not rule provenance.
    # Until the shared audited evaluator/issuer is wired, a live draw must stop
    # before changing deck order, hand contents, or GameState revision.
    return stop(DecisionStatus.UNKNOWN, "正規のドロー置換・誘発・移動認証が未接続です")

    if not replacement_and_prevention_checked:
        return stop(DecisionStatus.UNKNOWN, "ドロー置換・禁止効果が未確認です")
    if not draw_triggers_checked_and_resolved:
        return stop(DecisionStatus.UNKNOWN, "ドローに関係する誘発能力の検出・解決が未確認です")
    if top_card_instance_id is None or not top_card_instance_id.strip():
        return stop(DecisionStatus.UNKNOWN, "山札の一番上のカードを特定できません")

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
    if not deck.cards:
        return stop(DecisionStatus.UNKNOWN, "山札切れに伴う敗北判定を含む処理は未対応です")
    if deck.cards[0].instance_id != top_card_instance_id:
        return stop(DecisionStatus.UNKNOWN, "指定カードが山札の一番上と一致しません")

    card = deck.cards[0]
    new_deck = replace(deck, cards=deck.cards[1:])
    new_hand = replace(hand, cards=hand.cards + (card,))
    new_zones = tuple(new_deck if z.zone_id == deck_zone_id else
                      new_hand if z.zone_id == hand_zone_id else z
                      for z in game_state.zones)
    updated = replace(game_state, zones=new_zones, revision=game_state.revision + 1)
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ドロー後のゲーム状態が不整合です")
    return DrawActionResult(
        RuleDecision(DecisionStatus.LEGAL, "確認済みの山札最上段カードを手札に移動しました", source),
        updated, 1,
    )

"""Commit the final hand movement of a fully processed one-card draw.

The deck's top card is represented by index 0 in this engine. Replacement
effects and draw-trigger resolution must already be completed by DrawProcess.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState, ZoneKind
    from .draw_process import DrawProcess

from .draw_process import DrawPhase
from .card_resolution import move_resolved_card
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55: 114.1 / 114.4 / 114.5"


@dataclass(frozen=True)
class DrawCommitResult:
    decision: RuleDecision
    game_state: GameState
    draw_process: DrawProcess


def commit_processed_draw_to_hand(
    game_state: GameState,
    draw_process: DrawProcess,
    *,
    deck_zone_id: str,
    hand_zone_id: str,
    top_card_instance_id: str,
) -> DrawCommitResult:
    """Move exactly the verified top card to hand after draw triggers finish."""
    from duelmasters_ai.game.state import GameState, ZoneKind

    def stop(status, reason):
        return DrawCommitResult(RuleDecision(status, reason, SOURCE), game_state, draw_process)

    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")
    if draw_process.phase is not DrawPhase.ADD_TO_HAND:
        return stop(DecisionStatus.ILLEGAL, "ドロー誘発能力の解決完了前、またはドロー処理完了後です")
    if not draw_process.card_actually_drawn or draw_process.draw_triggers_pending:
        return stop(DecisionStatus.UNKNOWN, "実際のドローと誘発能力の解決状態が一致しません")
    if not draw_process.replacement_processed:
        return stop(DecisionStatus.UNKNOWN, "ドロー置換効果の確認が完了していません")
    if not all(x.strip() for x in (deck_zone_id, hand_zone_id, top_card_instance_id)):
        return stop(DecisionStatus.UNKNOWN, "山札・手札・カードを特定できません")
    zones = {z.zone_id: z for z in game_state.zones}
    deck, hand = zones.get(deck_zone_id), zones.get(hand_zone_id)
    if deck is None or hand is None:
        return stop(DecisionStatus.UNKNOWN, "山札または手札ゾーンがありません")
    if deck.kind is not ZoneKind.DECK or hand.kind is not ZoneKind.HAND:
        return stop(DecisionStatus.UNKNOWN, "山札から手札への移動であることを公式ゾーン種別で確認できません")
    if deck.owner_id != draw_process.player_id or hand.owner_id != draw_process.player_id:
        return stop(DecisionStatus.ILLEGAL, "ドローするプレイヤー自身の山札・手札ではありません")

    # A caller-created DrawProcess and internally supplied True flags are not
    # trusted provenance. Keep the physical card and state untouched until the
    # shared audited draw/movement evidence issuer is connected.
    return stop(DecisionStatus.UNKNOWN, "正規のドロー処理・ゾーン移動認証が未接続です")

    if not deck.cards or deck.cards[0].instance_id != top_card_instance_id:
        return stop(DecisionStatus.UNKNOWN, "指定カードが山札の一番上であることを確認できません")

    moved = move_resolved_card(
        game_state,
        player_id=draw_process.player_id,
        card_instance_id=top_card_instance_id,
        source_zone_id=deck_zone_id,
        destination_zone_id=hand_zone_id,
        resolution_complete=True,
        destination_rule_checked=True,
        movement_authorization_checked=True,
        movement_authorized=True,
        destination_tapped=False,
    )
    if moved.decision.status is not DecisionStatus.LEGAL:
        return stop(moved.decision.status, moved.decision.reason)
    finished, updated_process = draw_process.finish_add_to_hand(card_moved_to_hand=True)
    if finished.status is not DecisionStatus.LEGAL:
        return stop(finished.status, finished.reason)
    return DrawCommitResult(
        RuleDecision(DecisionStatus.LEGAL, "誘発能力の解決後、山札の一番上のカードを手札に加えました", SOURCE),
        moved.game_state,
        updated_process,
    )

"""""Apply a narrowly verified replacement outcome to immutable game state.

This module handles only two explicitly verified outcomes for one physical card:
moving it to another zone, or retaining it in its current zone. It does not
discover replacement effects, infer their outcomes, or model non-zone effects.
"""
from dataclasses import dataclass

from duelmasters_ai.game.state import GameState
from .card_resolution import move_resolved_card
from .replacement_effects import ReplacementEventStatus, ReplacementWindow
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55: 609.3 / 609.4 / 609.8"


@dataclass(frozen=True)
class ReplacementApplicationResult:
    decision: RuleDecision
    game_state: GameState
    replacement_window: ReplacementWindow


def apply_verified_zone_replacement(
    game_state: GameState,
    *,
    replacement_window: ReplacementWindow,
    replacement_id: str,
    player_id: str,
    card_instance_id: str,
    source_zone_id: str,
    outcome_kind: str,
    resulting_event_description: str,
    replacement_outcome_verified: bool,
    destination_zone_id: str | None = None,
    destination_tapped: bool = False,
) -> ReplacementApplicationResult:
    """Atomically record and apply a verified move-or-retain replacement."""
    def stop(status: DecisionStatus, reason: str) -> ReplacementApplicationResult:
        return ReplacementApplicationResult(
            RuleDecision(status, reason, SOURCE), game_state, replacement_window
        )

    if not isinstance(replacement_window, ReplacementWindow):
        return stop(DecisionStatus.UNKNOWN, "共通の置換ウィンドウを検証できません")
    if replacement_window.event.status is not ReplacementEventStatus.OPEN:
        return stop(DecisionStatus.UNKNOWN, "置換イベントが未解決状態ではありません")
    if not isinstance(card_instance_id, str) or not card_instance_id.strip():
        return stop(DecisionStatus.UNKNOWN, "置換対象の物理カードを特定できません")
    if replacement_window.event.subject_instance_id != card_instance_id:
        return stop(DecisionStatus.UNKNOWN, "置換イベントと物理カードが一致しません")
    if not isinstance(replacement_id, str) or not replacement_id.strip():
        return stop(DecisionStatus.UNKNOWN, "適用する置換効果を特定できません")
    if not isinstance(player_id, str) or not player_id.strip():
        return stop(DecisionStatus.UNKNOWN, "カード所有者を特定できません")
    if not isinstance(source_zone_id, str) or not source_zone_id.strip():
        return stop(DecisionStatus.UNKNOWN, "カードの現在ゾーンを特定できません")
    if type(replacement_outcome_verified) is not bool or not replacement_outcome_verified:
        return stop(DecisionStatus.UNKNOWN, "置換後の結果が公式根拠で確認されていません")
    if not isinstance(resulting_event_description, str) or not resulting_event_description.strip():
        return stop(DecisionStatus.UNKNOWN, "置換後イベントの内容を記録できません")
    if type(destination_tapped) is not bool:
        return stop(DecisionStatus.UNKNOWN, "移動後のタップ状態が不正です")

    eligible_decision, eligible_ids = replacement_window.eligible_choices()
    if eligible_decision.status is not DecisionStatus.LEGAL:
        return stop(eligible_decision.status, eligible_decision.reason)
    if replacement_id not in eligible_ids:
        return stop(DecisionStatus.ILLEGAL, "現在のルール順で選択できない置換効果です")

    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")
    zones = {zone.zone_id: zone for zone in game_state.zones}
    source = zones.get(source_zone_id)
    if source is None:
        return stop(DecisionStatus.UNKNOWN, "カードの現在ゾーンが存在しません")
    matches = [card for card in source.cards if card.instance_id == card_instance_id]
    if len(matches) != 1:
        return stop(DecisionStatus.ILLEGAL, "置換対象カードが指定ゾーンに一意に存在しません")
    card = matches[0]
    if card.owner_id != player_id:
        return stop(DecisionStatus.ILLEGAL, "置換対象カードの所有者が一致しません")
    if source.owner_id not in (None, player_id):
        return stop(DecisionStatus.ILLEGAL, "移動元ゾーンの所有者が一致しません")

    if outcome_kind == "retain":
        if destination_zone_id is not None:
            return stop(DecisionStatus.UNKNOWN, "保持結果に移動先ゾーンは指定できません")
        updated_state = game_state
    elif outcome_kind == "move":
        if not isinstance(destination_zone_id, str) or not destination_zone_id.strip():
            return stop(DecisionStatus.UNKNOWN, "置換後の移動先ゾーンを特定できません")
        destination = zones.get(destination_zone_id)
        if destination is None:
            return stop(DecisionStatus.UNKNOWN, "置換後の移動先ゾーンが存在しません")
        if destination.owner_id not in (None, player_id):
            return stop(DecisionStatus.ILLEGAL, "移動先ゾーンの所有者が一致しません")
        moved = move_resolved_card(
            game_state,
            player_id=player_id,
            card_instance_id=card_instance_id,
            source_zone_id=source_zone_id,
            destination_zone_id=destination_zone_id,
            resolution_complete=True,
            destination_rule_checked=True,
            movement_authorization_checked=True,
            movement_authorized=True,
            destination_tapped=destination_tapped,
        )
        if moved.decision.status is not DecisionStatus.LEGAL:
            return stop(moved.decision.status, moved.decision.reason)
        updated_state = moved.game_state
    else:
        return stop(DecisionStatus.UNKNOWN, "未対応の置換結果です。専用の解決処理が必要です")

    applied_decision, applied_window = replacement_window.apply(
        replacement_id,
        replacement_outcome_verified=True,
        resulting_event_description=resulting_event_description,
    )
    if applied_decision.status is not DecisionStatus.LEGAL:
        return stop(applied_decision.status, applied_decision.reason)
    return ReplacementApplicationResult(
        RuleDecision(DecisionStatus.LEGAL, "確認済みの置換結果とイベント状態を一括で反映しました", SOURCE),
        updated_state,
        applied_window,
    )

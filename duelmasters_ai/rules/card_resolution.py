"""Verified, explicit card-zone movement after a completed resolution.

The caller must determine the correct destination from the official rules and
card text. This module never guesses whether a card belongs in the battle,
graveyard, mana, or another zone.
"""
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from .status import DecisionStatus, RuleDecision

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState

SOURCE = "総合ゲームルール Ver.1.55: カードの実行後の処理（移動先は個別ルール確認必須）"


@dataclass(frozen=True)
class CardMoveResult:
    decision: RuleDecision
    game_state: "GameState"


def move_resolved_card(
    game_state: "GameState",
    *,
    player_id: str,
    card_instance_id: str,
    source_zone_id: str,
    destination_zone_id: str,
    resolution_complete: bool,
    destination_rule_checked: bool,
    movement_authorization_checked: bool,
    movement_authorized: bool,
    destination_tapped: bool,
) -> CardMoveResult:
    """Move exactly one resolved card, only after its destination is verified."""
    from duelmasters_ai.game.state import GameState, ZoneState

    def stop(status, reason):
        return CardMoveResult(RuleDecision(status, reason, SOURCE), game_state)

    if not resolution_complete:
        return stop(DecisionStatus.ILLEGAL, "カードの効果解決が完了していません")
    if not destination_rule_checked:
        return stop(DecisionStatus.UNKNOWN, "カード種類・効果・置換効果から移動先を確認できていません")
    if not movement_authorization_checked:
        return stop(DecisionStatus.UNKNOWN, "そのカードを移動させる権限・効果を確認できていません")
    if not movement_authorized:
        return stop(DecisionStatus.ILLEGAL, "カード移動を行う権限または効果がありません")
    if not all(x.strip() for x in (player_id, card_instance_id, source_zone_id, destination_zone_id)):
        return stop(DecisionStatus.UNKNOWN, "プレイヤー・カード・ゾーンを特定できません")
    if source_zone_id == destination_zone_id:
        return stop(DecisionStatus.UNKNOWN, "移動元と移動先が同一です")

    errors = game_state.validate_structure()
    if errors:
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗: " + "; ".join(errors))

    zones = {z.zone_id: z for z in game_state.zones}
    source = zones.get(source_zone_id)
    destination = zones.get(destination_zone_id)
    if source is None or destination is None:
        return stop(DecisionStatus.UNKNOWN, "移動元または移動先ゾーンを特定できません")

    matches = [card for card in source.cards if card.instance_id == card_instance_id]
    if len(matches) != 1:
        return stop(DecisionStatus.ILLEGAL, "カードが指定した移動元ゾーンに存在しません")
    card = matches[0]
    # A single-card mover cannot safely detach a component from a
    # multi-card permanent or an attached-card relationship. Such moves need
    # a dedicated simultaneous-movement resolver with verified rule facts.
    if any(card_instance_id in composition.component_instance_ids
           for composition in game_state.compositions):
        return stop(DecisionStatus.UNKNOWN,
                    "複数カード構成の一部です。構成全体を扱う専用移動処理が必要です")
    if any(card_instance_id in (item.castle_instance_id, item.shield_instance_id)
           for item in game_state.castle_fortifications):
        return stop(DecisionStatus.UNKNOWN,
                    "城で要塞化されたシールドです。S・トリガー処理後の専用移動処理が必要です")
    if any(card_instance_id in (item.weapon_instance_id, item.host_instance_id)
           for item in game_state.weapon_attachments):
        return stop(DecisionStatus.UNKNOWN,
                    "ドラグハート・ウエポンの装備関係に含まれています。専用の離脱・状況起因処理が必要です")
    if any(card_instance_id in (attachment.aura_instance_id, attachment.host_instance_id)
           for attachment in game_state.aura_attachments):
        return stop(DecisionStatus.UNKNOWN,
                    "オーラ装着関係に含まれています。同時移動を扱う専用処理が必要です")
    if any(c.instance_id == card_instance_id for c in destination.cards):
        return stop(DecisionStatus.UNKNOWN, "移動先に同じカードインスタンスが既に存在します")

    moved = replace(card, tapped=destination_tapped)
    new_source = replace(source, cards=tuple(c for c in source.cards if c.instance_id != card_instance_id))
    new_destination = replace(destination, cards=destination.cards + (moved,))
    new_zones = tuple(
        new_source if z.zone_id == source_zone_id else
        new_destination if z.zone_id == destination_zone_id else z
        for z in game_state.zones
    )
    updated = GameState(
        game_state.players, new_zones, game_state.active_player_id,
        game_state.revision + 1,
        compositions=game_state.compositions,
        aura_attachments=game_state.aura_attachments,
        # Rule 303.5: a Crossgear remains in the battle zone when its host
        # leaves; rule 303.3d: its phase is independent of the host.
        # Moving either card ends only the attachment relationship.
        castle_fortifications=game_state.castle_fortifications,
        crossgear_attachments=tuple(
            attachment for attachment in game_state.crossgear_attachments
            if card_instance_id not in (
                attachment.crossgear_instance_id, attachment.host_instance_id
            )
        ),
    )
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "移動後のゲーム状態が不整合です")
    return CardMoveResult(
        RuleDecision(DecisionStatus.LEGAL, "確認済みの移動先へカードを移動しました", SOURCE),
        updated,
    )

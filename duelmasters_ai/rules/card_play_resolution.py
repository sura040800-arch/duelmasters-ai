"""Fail-closed post-play movement until a shared trusted receipt exists.

Official basis: Comprehensive Game Rules Ver.1.55, 301.2, 302.2 and
601.1f-601.1g. Caller booleans and card-kind strings are not authorization.
"""
from dataclasses import dataclass
from typing import Literal

from .card_resolution import CardMoveResult
from .status import DecisionStatus, RuleDecision

CardPlayKind = Literal["creature", "spell"]
SOURCE = "総合ゲームルール Ver.1.55: 301.2 / 302.2 / 601.1f-601.1g"


@dataclass(frozen=True)
class CardPlayResolution:
    decision: RuleDecision
    result: CardMoveResult | None = None


def resolve_basic_card_play(
    game_state,
    *,
    card_kind: str,
    card_kind_checked: bool,
    player_id: str,
    card_instance_id: str,
    source_zone_id: str,
    battle_zone_id: str,
    graveyard_zone_id: str,
    summon_completed: bool,
    spell_text_processed_in_order: bool,
    replacement_effects_checked: bool,
    movement_authorization_checked: bool,
    movement_authorized: bool,
    creature_enters_tapped: bool,
) -> CardPlayResolution:
    """Do not move a card without the integration-owned one-use receipt.

    The legacy arguments remain temporarily for call-site compatibility only.
    None of them, alone or in combination, proves card identity/type,
    resolution, replacement handling, or movement authority.
    """
    return CardPlayResolution(
        RuleDecision(
            DecisionStatus.UNKNOWN,
            "共有発行器の現行GameState・物理カード・実行イベント・移動先に束縛された一回限りの証拠が未接続です",
            SOURCE,
        )
    )


def _apply_verified_basic_card_play_transition(
    game_state,
    *,
    player_id: str,
    card_instance_id: str,
    source_zone_id: str,
    destination_zone_id: str,
    card_kind: str,
    creature_enters_tapped: bool = False,
) -> CardPlayResolution:
    """Test-only final movement after a separate trusted resolution decision.

    This private primitive is not called by resolve_basic_card_play and is
    never an authorization source. It models only an ordinary, unattached
    hand card moving to its already-determined destination. Card text,
    summon legality, spell effects, and replacement effects must have been
    resolved elsewhere; fixtures cannot establish those facts.
    """
    from dataclasses import replace
    from duelmasters_ai.game import GameState, ZoneKind

    def stop(reason: str) -> CardPlayResolution:
        return CardPlayResolution(
            RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)
        )

    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return stop("カード実行後のゲーム状態を検証できません")
    if any(
        not isinstance(value, str) or not value.strip()
        for value in (player_id, card_instance_id, source_zone_id, destination_zone_id)
    ):
        return stop("プレイヤー・物理カード・ゾーンIDが不正です")
    if type(creature_enters_tapped) is not bool:
        return stop("クリーチャーの位相を検証できません")
    if type(card_kind) is not str:
        return stop("カード種類の型を検証できません")
    expected_destination = {
        "creature": ZoneKind.BATTLE,
        "spell": ZoneKind.GRAVEYARD,
    }.get(card_kind)
    if expected_destination is None:
        return stop("未対応のカード種類です")
    if source_zone_id == destination_zone_id:
        return stop("移動元と移動先が同一です")

    zones = {zone.zone_id: zone for zone in game_state.zones}
    source = zones.get(source_zone_id)
    destination = zones.get(destination_zone_id)
    if (
        source is None or destination is None
        or source.kind is not ZoneKind.HAND
        or destination.kind is not expected_destination
        or source.owner_id != player_id
        or (card_kind == "spell" and destination.owner_id != player_id)
        or (card_kind == "creature" and destination.owner_id is not None)
    ):
        return stop("通常の手札からの移動先またはゾーン所有者を確認できません")

    matches = [card for card in source.cards if card.instance_id == card_instance_id]
    if len(matches) != 1:
        return stop("対象の物理カードが手札に一意に存在しません")
    card = matches[0]
    if card.owner_id != player_id:
        return stop("対象の物理カードの所有者が一致しません")
    physical_occurrences = sum(
        candidate.instance_id == card_instance_id
        for zone in game_state.zones
        for candidate in zone.cards
    )
    if physical_occurrences != 1:
        return stop("対象の物理カードIDがゲーム全体で一意ではありません")
    if any(
        card_instance_id in composition.component_instance_ids
        for composition in game_state.compositions
    ) or any(
        card_instance_id in (item.aura_instance_id, item.host_instance_id)
        for item in game_state.aura_attachments
    ) or any(
        card_instance_id in (item.crossgear_instance_id, item.host_instance_id)
        for item in game_state.crossgear_attachments
    ) or any(
        card_instance_id in (item.weapon_instance_id, item.host_instance_id)
        for item in game_state.weapon_attachments
    ) or any(
        card_instance_id in (item.castle_instance_id, item.shield_instance_id)
        for item in game_state.castle_fortifications
    ):
        return stop("複数カード構成または装着関係を含むため専用処理が必要です")

    moved = replace(
        card,
        tapped=creature_enters_tapped if card_kind == "creature" else card.tapped,
    )
    new_source = replace(
        source, cards=tuple(item for item in source.cards if item.instance_id != card_instance_id)
    )
    new_destination = replace(destination, cards=destination.cards + (moved,))
    updated = replace(
        game_state,
        zones=tuple(
            new_source if zone.zone_id == source_zone_id else
            new_destination if zone.zone_id == destination_zone_id else zone
            for zone in game_state.zones
        ),
        revision=game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop("カード移動後のゲーム状態が不整合です")

    after_zones = {zone.zone_id: zone for zone in updated.zones}
    after_source = after_zones[source_zone_id]
    after_destination = after_zones[destination_zone_id]
    if (
        any(item.instance_id == card_instance_id for item in after_source.cards)
        or sum(item.instance_id == card_instance_id for item in after_destination.cards) != 1
        or next(item for item in after_destination.cards if item.instance_id == card_instance_id)
        != moved
        or moved.card_definition_id != card.card_definition_id
        or moved.owner_id != card.owner_id
        or moved.current_face_id != card.current_face_id
        or moved.physical_orientation != card.physical_orientation
        or updated.revision != game_state.revision + 1
        or any(
            after_zones[zone.zone_id] != zone
            for zone in game_state.zones
            if zone.zone_id not in (source_zone_id, destination_zone_id)
        )
    ):
        return stop("移動後の物理カード同一性または無関係状態の保存に失敗しました")

    return CardPlayResolution(
        RuleDecision(
            DecisionStatus.LEGAL,
            "評価済みの通常カード移動プリミティブを適用しました（本番認証ではありません）",
            SOURCE,
        ),
        CardMoveResult(
            RuleDecision(DecisionStatus.LEGAL, "テスト専用の確定移動", SOURCE),
            updated,
        ),
    )

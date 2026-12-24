"""Castle fortification and shield-departure processing (rules 304.1-304.3)."""
from dataclasses import dataclass, replace

from duelmasters_ai.game.card_definition import CardCatalog
from duelmasters_ai.game.state import CastleFortification, GameState, ZoneKind
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 304.1-304.3; 701.19a"


@dataclass(frozen=True)
class CastleActionResult:
    decision: RuleDecision
    game_state: GameState


def fortify_castle(
    game_state: GameState,
    *,
    card_catalog: CardCatalog,
    player_id: str,
    castle_instance_id: str,
    shield_instance_id: str,
    hand_zone_id: str,
    shield_zone_id: str,
    timing_verified: bool,
    cost_payment_checked: bool,
    cost_paid: bool,
) -> CastleActionResult:
    """Move a Castle from hand onto an existing shield after verified cost payment.

    The current state model treats each shield card as an individually
    addressable shield. Multi-card shield stacks require a separate grouping
    model and are rejected when represented as a composition.
    """
    def stop(status: DecisionStatus, reason: str) -> CastleActionResult:
        return CastleActionResult(RuleDecision(status, reason, SOURCE), game_state)

    if not timing_verified:
        return stop(DecisionStatus.UNKNOWN, "ターン・プレイヤーのメインステップであることを確認できていません")
    if not cost_payment_checked:
        return stop(DecisionStatus.UNKNOWN, "城のマナコスト支払いを確認できていません")
    if not cost_paid:
        return stop(DecisionStatus.ILLEGAL, "城のマナコストが支払われていません")
    if not all(isinstance(value, str) and value.strip() for value in (
        player_id, castle_instance_id, shield_instance_id, hand_zone_id, shield_zone_id
    )):
        return stop(DecisionStatus.UNKNOWN, "プレイヤー・城・シールド・ゾーンを特定できません")
    if hand_zone_id == shield_zone_id:
        return stop(DecisionStatus.UNKNOWN, "手札とシールドゾーンが同一です")

    errors = game_state.validate_structure()
    if errors:
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗: " + "; ".join(errors))
    zones = {zone.zone_id: zone for zone in game_state.zones}
    hand = zones.get(hand_zone_id)
    shields = zones.get(shield_zone_id)
    if hand is None or shields is None:
        return stop(DecisionStatus.UNKNOWN, "手札またはシールドゾーンを特定できません")
    if hand.kind is not ZoneKind.HAND or shields.kind is not ZoneKind.SHIELD:
        return stop(DecisionStatus.UNKNOWN, "要塞化には公式ゾーン種別 HAND から SHIELD への移動確認が必要です")
    castle_matches = [card for card in hand.cards if card.instance_id == castle_instance_id]
    shield_matches = [card for card in shields.cards if card.instance_id == shield_instance_id]
    if len(castle_matches) != 1:
        return stop(DecisionStatus.ILLEGAL, "城が指定したプレイヤーの手札にありません")
    if len(shield_matches) != 1:
        return stop(DecisionStatus.ILLEGAL, "要塞化するシールドが指定したシールドゾーンにありません")
    castle = castle_matches[0]
    shield = shield_matches[0]
    if castle.owner_id != player_id or shield.owner_id != player_id:
        return stop(DecisionStatus.ILLEGAL, "自分の城で自分のシールドを要塞化する必要があります")
    if any(castle_instance_id in composition.component_instance_ids
           or shield_instance_id in composition.component_instance_ids
           for composition in game_state.compositions):
        return stop(DecisionStatus.UNKNOWN, "構成カードを含むシールドは現在のモデルで安全に要塞化できません")

    definitions = {}
    for definition in card_catalog.definitions:
        if definition.card_definition_id in definitions:
            return stop(DecisionStatus.UNKNOWN, "カードカタログ内の定義IDが重複しています")
        definitions[definition.card_definition_id] = definition
    definition = definitions.get(castle.card_definition_id)
    if definition is None:
        return stop(DecisionStatus.UNKNOWN, "城の公式カード定義がありません")
    if definition.validate():
        return stop(DecisionStatus.UNKNOWN, "城のカード定義の検証に失敗しました")
    if len(definition.faces) != 1:
        return stop(DecisionStatus.UNKNOWN, "複数面カードの有効面を特定できません")
    if "城" not in definition.faces[0].card_types:
        return stop(DecisionStatus.UNKNOWN, "公式カード定義から城であることを確認できません")
    if any(item.castle_instance_id == castle_instance_id
           for item in game_state.castle_fortifications):
        return stop(DecisionStatus.ILLEGAL, "この城はすでに要塞化しています")

    new_hand = replace(hand, cards=tuple(c for c in hand.cards if c.instance_id != castle_instance_id))
    new_shields = replace(shields, cards=shields.cards + (castle,))
    updated = replace(
        game_state,
        zones=tuple(new_hand if z.zone_id == hand_zone_id else
                    new_shields if z.zone_id == shield_zone_id else z
                    for z in game_state.zones),
        castle_fortifications=game_state.castle_fortifications + (
            CastleFortification(castle_instance_id, shield_instance_id),
        ),
        revision=game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "要塞化後のゲーム状態が不整合です")
    return CastleActionResult(
        RuleDecision(DecisionStatus.LEGAL, "城をシールドに付けて要塞化しました", SOURCE),
        updated,
    )


def resolve_fortified_shield_departure(
    game_state: GameState,
    *,
    shield_instance_id: str,
    shield_zone_id: str,
    shield_destination_zone_id: str,
    graveyard_zone_id: str,
    shield_departure_committed: bool,
    shield_trigger_window_completed: bool,
) -> CastleActionResult:
    """Move a departing shield and all attached Castles after its S-trigger window.

    Rule 304.3 moves each attached Castle from the shield zone to its owner's
    graveyard after the shield's S-trigger abilities have resolved. This
    function deliberately does not resolve those abilities itself.
    """
    def stop(status: DecisionStatus, reason: str) -> CastleActionResult:
        return CastleActionResult(RuleDecision(status, reason, SOURCE), game_state)

    if not shield_departure_committed:
        return stop(DecisionStatus.ILLEGAL, "シールドがシールドゾーンを離れる処理が確定していません")
    if not shield_trigger_window_completed:
        return stop(DecisionStatus.UNKNOWN, "シールドのS・トリガー等の処理が完了していません")
    if not all(isinstance(value, str) and value.strip() for value in (
        shield_instance_id, shield_zone_id, shield_destination_zone_id, graveyard_zone_id
    )):
        return stop(DecisionStatus.UNKNOWN, "シールドまたは移動先ゾーンを特定できません")
    if shield_zone_id == shield_destination_zone_id:
        return stop(DecisionStatus.UNKNOWN, "シールドの移動元と移動先が同一です")

    errors = game_state.validate_structure()
    if errors:
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗: " + "; ".join(errors))
    zones = {zone.zone_id: zone for zone in game_state.zones}
    source = zones.get(shield_zone_id)
    destination = zones.get(shield_destination_zone_id)
    graveyard = zones.get(graveyard_zone_id)
    if source is None or destination is None or graveyard is None:
        return stop(DecisionStatus.UNKNOWN, "シールド/移動先/墓地ゾーンを特定できません")
    if source.kind is not ZoneKind.SHIELD:
        return stop(DecisionStatus.UNKNOWN, "移動元が公式ゾーン種別 SHIELD ではありません")
    if destination.kind is None:
        return stop(DecisionStatus.UNKNOWN, "シールドの移動先ゾーン種別が未確認です")
    if graveyard.kind is not ZoneKind.GRAVEYARD:
        return stop(DecisionStatus.UNKNOWN, "要塞化していた城の移動先が公式ゾーン種別 GRAVEYARD ではありません")
    if shield_destination_zone_id == graveyard_zone_id:
        destination = graveyard
    shields = [card for card in source.cards if card.instance_id == shield_instance_id]
    if len(shields) != 1:
        return stop(DecisionStatus.ILLEGAL, "対象シールドが指定したシールドゾーンにありません")
    attached_ids = tuple(item.castle_instance_id for item in game_state.castle_fortifications
                         if item.shield_instance_id == shield_instance_id)
    castle_cards = []
    for castle_id in attached_ids:
        matches = [card for card in source.cards if card.instance_id == castle_id]
        if len(matches) != 1:
            return stop(DecisionStatus.UNKNOWN, "要塞化している城がシールドゾーンにありません")
        castle_cards.append(matches[0])

    moving_ids = {shield_instance_id, *attached_ids}
    new_source = replace(source, cards=tuple(c for c in source.cards if c.instance_id not in moving_ids))
    moved_shield = shields[0]
    new_destination_cards = destination.cards + (moved_shield,)
    new_graveyard_cards = graveyard.cards + tuple(castle_cards)
    if shield_destination_zone_id == graveyard_zone_id:
        new_graveyard_cards = graveyard.cards + (moved_shield,) + tuple(castle_cards)
    updated_zones = []
    for zone in game_state.zones:
        if zone.zone_id == shield_zone_id:
            updated_zones.append(new_source)
        elif zone.zone_id == shield_destination_zone_id and shield_destination_zone_id == graveyard_zone_id:
            updated_zones.append(replace(zone, cards=new_graveyard_cards))
        elif zone.zone_id == shield_destination_zone_id:
            updated_zones.append(replace(zone, cards=new_destination_cards))
        elif zone.zone_id == graveyard_zone_id:
            updated_zones.append(replace(zone, cards=new_graveyard_cards))
        else:
            updated_zones.append(zone)
    updated = replace(
        game_state,
        zones=tuple(updated_zones),
        castle_fortifications=tuple(
            item for item in game_state.castle_fortifications
            if item.shield_instance_id != shield_instance_id
        ),
        revision=game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "シールド離脱後のゲーム状態が不整合です")
    return CastleActionResult(
        RuleDecision(DecisionStatus.LEGAL, "シールドを移動し、要塞化していた全ての城を墓地に置きました", SOURCE),
        updated,
    )

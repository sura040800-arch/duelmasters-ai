"""Verified baseline mana-charge movement for the normal charge step.

Official Comprehensive Game Rules Ver.1.55: 503.1-503.2, 105.1-105.4a,
106.2a-106.2b. This handles only the ordinary hand-to-mana charge.
Replacement effects and card-specific instructions must be checked externally.
"""
from dataclasses import dataclass, replace

from duelmasters_ai.game.state import GameState, ZoneKind
from .status import DecisionStatus, RuleDecision


@dataclass(frozen=True)
class ManaChargeResult:
    decision: RuleDecision
    game_state: GameState


def perform_mana_charge(
    game_state: GameState,
    *,
    player_id: str,
    hand_zone_id: str,
    mana_zone_id: str,
    card_instance_id: str,
    charges_already_made: int,
    allowed_charges_this_step: int,
    is_multicolor_card: bool,
    placement_effects_checked: bool,
) -> ManaChargeResult:
    """Move one selected card from hand to mana, immutably.

    The caller supplies the card's whole-card civilization classification.
    Unknown replacement/placement effects stop the operation. Every charged
    card is inverted; multicolor cards are also tapped (rules 503.1, 405.1).
    """
    def result(status, reason):
        return ManaChargeResult(
            RuleDecision(status, reason,
                         "総合ゲームルール Ver.1.55 503.1-503.2, 105.1-105.4a, 106.2"),
            game_state,
        )

    if not placement_effects_checked:
        return result(DecisionStatus.UNKNOWN, "マナゾーンへの置き方に影響する効果が未確認です")
    if not isinstance(is_multicolor_card, bool):
        return result(DecisionStatus.UNKNOWN, "多色カード判定が bool で確認できません")
    if (not isinstance(player_id, str) or not player_id.strip()
            or not isinstance(card_instance_id, str) or not card_instance_id.strip()):
        return result(DecisionStatus.UNKNOWN, "プレイヤーまたはカード識別情報が不正です")
    if charges_already_made < 0 or allowed_charges_this_step < 0:
        return result(DecisionStatus.UNKNOWN, "マナチャージ回数が不正です")
    if charges_already_made >= allowed_charges_this_step:
        return result(DecisionStatus.ILLEGAL, "このステップで可能なマナチャージ回数を超えています")
    errors = game_state.validate_structure()
    if errors:
        return result(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗: " + "; ".join(errors))

    zones = {zone.zone_id: zone for zone in game_state.zones}
    hand, mana = zones.get(hand_zone_id), zones.get(mana_zone_id)
    if hand is None or mana is None:
        return result(DecisionStatus.UNKNOWN, "手札またはマナゾーンを特定できません")
    if hand.kind is not ZoneKind.HAND or mana.kind is not ZoneKind.MANA:
        return result(DecisionStatus.UNKNOWN, "移動元が手札、移動先がマナゾーンであることを公式ゾーン種別で確認できません")
    if hand.owner_id != player_id or mana.owner_id != player_id:
        return result(DecisionStatus.ILLEGAL, "自分の手札から自分のマナゾーンへのチャージではありません")
    if hand_zone_id == mana_zone_id:
        return result(DecisionStatus.UNKNOWN, "移動元と移動先のゾーンが同一です")
    matches = [card for card in hand.cards if card.instance_id == card_instance_id]
    if len(matches) != 1:
        return result(DecisionStatus.ILLEGAL, "選択したカードが手札に1枚存在しません")

    card = matches[0]
    moved_card = replace(card, tapped=is_multicolor_card, physical_orientation="inverted")
    new_hand = replace(
        hand, cards=tuple(item for item in hand.cards if item.instance_id != card_instance_id)
    )
    new_mana = replace(mana, cards=mana.cards + (moved_card,))
    new_zones = tuple(new_hand if z.zone_id == hand_zone_id else
                      new_mana if z.zone_id == mana_zone_id else z
                      for z in game_state.zones)
    updated = replace(game_state, zones=new_zones, revision=game_state.revision + 1)
    updated_errors = updated.validate_structure()
    if updated_errors:
        return result(DecisionStatus.UNKNOWN, "移動後のゲーム状態が不整合: " + "; ".join(updated_errors))
    return ManaChargeResult(
        RuleDecision(DecisionStatus.LEGAL,
                     "手札からマナゾーンへ1枚移動。多色カードはタップ状態、単色・無色カードはアンタップ状態で配置",
                     "総合ゲームルール Ver.1.55 503.1-503.2, 105.1-105.4a, 106.2"),
        updated,
    )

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

    The current public arguments include caller-asserted card classification
    and placement-effect completion flags. They are not trusted evidence and
    therefore cannot authorize a production zone transition.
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
    if (type(charges_already_made) is not int
            or type(allowed_charges_this_step) is not int
            or charges_already_made < 0 or allowed_charges_this_step < 0):
        return result(DecisionStatus.UNKNOWN, "マナチャージ回数が不正です")
    if charges_already_made >= allowed_charges_this_step:
        # Both counts are caller inputs, not an authoritative turn/charge
        # allowance. They cannot establish an ILLEGAL game action.
        return result(
            DecisionStatus.UNKNOWN,
            "マナチャージ回数の上限を信頼できるターン状態から確認できません",
        )
    try:
        errors = game_state.validate_structure()
    except Exception:
        return result(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査で例外が発生しました")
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

    # No production MANA_CHARGE evaluator/action/clause is registered with the
    # shared EvidenceIssuer yet. A caller bool is not a substitute for that
    # typed, state-bound, one-use evidence; stop before any state mutation.
    return result(
        DecisionStatus.UNKNOWN,
        "共有EvidenceIssuerの監査済みMANA_CHARGE証拠が未接続のため、カード分類・配置効果の自己申告では移動できません",
    )



def _apply_verified_mana_charge_transition(
    game_state: GameState,
    *,
    player_id: str,
    hand_zone_id: str,
    mana_zone_id: str,
    card_instance_id: str,
    whole_card_civilizations: tuple[str, ...],
    placement_effect_ids: tuple[str, ...] = (),
) -> ManaChargeResult:
    """Apply the narrow ordinary charge transition after trusted evaluation.

    This private primitive is deliberately not called by perform_mana_charge.
    Production remains UNKNOWN until the shared EvidenceIssuer's audited
    MANA_CHARGE evaluator is wired. Tests may reach this primitive only through
    an explicitly test-only fixture adapter; fixture facts are never authority
    for the public production path.

    Ver.1.55 503.1 and 405.1: move the same physical card from hand to mana,
    invert it, and enter it tapped iff the whole card has multiple civilizations.
    Colorless cards enter untapped. Unresolved replacement/card-specific placement
    outcomes are outside this slice and are rejected.
    """
    source = "総合ゲームルール Ver.1.55 503.1-503.2, 405.1, 106.2a-106.2c"

    def stop(reason: str) -> ManaChargeResult:
        return ManaChargeResult(RuleDecision(DecisionStatus.UNKNOWN, reason, source), game_state)

    valid = {"光", "水", "闇", "火", "自然"}
    if (not isinstance(game_state, GameState) or game_state.validate_structure()
            or not all(isinstance(x, str) and x.strip() for x in
                       (player_id, hand_zone_id, mana_zone_id, card_instance_id))):
        return stop("検証済みチャージ遷移の状態または識別子が不正です")
    if (not isinstance(whole_card_civilizations, tuple)
            or any(not isinstance(x, str) or x not in valid for x in whole_card_civilizations)
            or len(whole_card_civilizations) != len(set(whole_card_civilizations))):
        return stop("カード全体の文明情報が不正または不明です")
    if placement_effect_ids:
        return stop("配置置換効果が存在する場合の移動先処理は未対応です")
    if (not isinstance(placement_effect_ids, tuple)
            or any(not isinstance(x, str) or not x.strip() for x in placement_effect_ids)
            or len(placement_effect_ids) != len(set(placement_effect_ids))):
        return stop("配置置換効果の識別情報が不正です")
    zones = {z.zone_id: z for z in game_state.zones}
    hand, mana = zones.get(hand_zone_id), zones.get(mana_zone_id)
    if (hand is None or mana is None or hand.kind is not ZoneKind.HAND
            or mana.kind is not ZoneKind.MANA or hand_zone_id == mana_zone_id):
        return stop("手札からマナへの通常移動先を確認できません")
    if hand.owner_id != player_id or mana.owner_id != player_id:
        return stop("手札・マナゾーンの所有者が一致しません")
    matches = [c for c in hand.cards if c.instance_id == card_instance_id]
    if len(matches) != 1:
        return stop("物理カードIDが手札内で一意ではありません")
    all_occurrences = sum(
        1 for z in game_state.zones for c in z.cards if c.instance_id == card_instance_id
    )
    if all_occurrences != 1:
        return stop("物理カードIDがゲーム状態内で一意ではありません")
    card = matches[0]
    if card.owner_id != player_id or card.current_face_id is not None:
        return stop("カード所有者または現在面の処理が未対応です")
    if any(card_instance_id in comp.component_instance_ids for comp in game_state.compositions):
        return stop("複数カード構成に属するカードは専用処理が必要です")
    if any(card_instance_id in {a.aura_instance_id, a.host_instance_id}
           for a in game_state.aura_attachments):
        return stop("オーラ関係に属するカードは専用処理が必要です")
    if any(card_instance_id in {a.crossgear_instance_id, a.host_instance_id}
           for a in game_state.crossgear_attachments):
        return stop("クロスギア関係に属するカードは専用処理が必要です")
    if any(card_instance_id in {a.weapon_instance_id, a.host_instance_id}
           for a in game_state.weapon_attachments):
        return stop("装備関係に属するカードは専用処理が必要です")
    if any(card_instance_id in {a.castle_instance_id, a.shield_instance_id}
           for a in game_state.castle_fortifications):
        return stop("城・要塞化シールド関係に属するカードは専用処理が必要です")
    if any(c.instance_id == card_instance_id for c in mana.cards):
        return stop("移動先に同一の物理カードが既に存在します")

    moved = replace(
        card,
        tapped=(len(whole_card_civilizations) > 1),
        physical_orientation="inverted",
    )
    new_hand = replace(hand, cards=tuple(c for c in hand.cards if c.instance_id != card_instance_id))
    new_mana = replace(mana, cards=mana.cards + (moved,))
    updated = replace(
        game_state,
        zones=tuple(new_hand if z.zone_id == hand_zone_id else
                    new_mana if z.zone_id == mana_zone_id else z for z in game_state.zones),
        revision=game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop("マナチャージ後のゲーム状態が不整合です")

    # Verify the committed transition, not just structural validity: the exact
    # physical instance must leave the source, occur once in the destination,
    # retain its definition/owner, and leave every unrelated zone unchanged.
    updated_zones = {z.zone_id: z for z in updated.zones}
    moved_occurrences = [
        (z.zone_id, candidate)
        for z in updated.zones
        for candidate in z.cards
        if candidate.instance_id == card_instance_id
    ]
    committed = updated_zones.get(mana_zone_id)
    if (
        len(moved_occurrences) != 1
        or moved_occurrences[0][0] != mana_zone_id
        or moved_occurrences[0][1] != moved
        or any(c.instance_id == card_instance_id for c in updated_zones[hand_zone_id].cards)
        or committed is None
        or sum(c.instance_id == card_instance_id for c in committed.cards) != 1
        or moved.owner_id != card.owner_id
        or moved.card_definition_id != card.card_definition_id
        or moved.instance_id != card.instance_id
        or updated.revision != game_state.revision + 1
    ):
        return stop("マナチャージ後の物理カード同一性または原子的遷移を確認できません")
    original_unrelated = {
        z.zone_id: z for z in game_state.zones
        if z.zone_id not in {hand_zone_id, mana_zone_id}
    }
    if any(updated_zones.get(zone_id) != zone for zone_id, zone in original_unrelated.items()):
        return stop("マナチャージ対象外ゾーンが変更されています")
    return ManaChargeResult(
        RuleDecision(DecisionStatus.LEGAL,
                     "検証済み通常マナチャージの物理カード移動を適用しました", source),
        updated,
    )

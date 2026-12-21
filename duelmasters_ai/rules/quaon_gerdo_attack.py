"""Fail-closed preflight for Quaon Gerdo's printed attack ability.

The official card text asks the opponent to choose one of their Elements,
one card in hand, and one card in mana, then put those three chosen objects
on the bottom of their deck in any order. This module validates only a
selection of three ordinary physical cards. It does not move or reorder them.
The caller must separately verify the selected card's official Element card type
using official card data. A battle-zone location alone is not sufficient.
Multi-card compositions remain UNKNOWN until their Element-selection and
departure handling are officially resolved and implemented.
"""
from dataclasses import dataclass

from .status import DecisionStatus, RuleDecision

SOURCE = (
    "公式カード情報《境界主クゥオーン・ゲルド》攻撃時能力 "
    "/ 総合ゲームルール Ver.1.55 316.1 / 公式Q&A 42987・45226"
)


@dataclass(frozen=True)
class QuaonGerdoAttackPlan:
    decision: RuleDecision
    selected_element_instance_id: str | None = None
    selected_hand_instance_id: str | None = None
    selected_mana_instance_id: str | None = None
    bottom_deck_order: tuple[str, ...] = ()


def plan_quaon_gerdo_attack_ability(
    game_state,
    *,
    opponent_id: str,
    battle_zone_id: str,
    hand_zone_id: str,
    mana_zone_id: str,
    deck_zone_id: str,
    selected_element_instance_id: str,
    selected_hand_instance_id: str,
    selected_mana_instance_id: str,
    bottom_deck_order: tuple[str, ...],
    attack_trigger_confirmed: bool,
    official_card_text_checked: bool,
    zone_identities_checked: bool,
    selected_element_type_verified: bool,
) -> QuaonGerdoAttackPlan:
    """Preflight opponent-chosen targets and their chosen bottom-deck order.

    Only a single physical Element represented by one card is supported.
    A component belonging to a multi-card composition returns UNKNOWN.
    No cards are moved, shuffled, or reordered.
    """
    def stop(status: DecisionStatus, reason: str) -> QuaonGerdoAttackPlan:
        return QuaonGerdoAttackPlan(RuleDecision(status, reason, SOURCE))

    if not attack_trigger_confirmed or not official_card_text_checked:
        return stop(DecisionStatus.UNKNOWN, "攻撃時能力の誘発または公式カードテキストを確認できません")
    if not zone_identities_checked:
        return stop(DecisionStatus.UNKNOWN, "バトルゾーン・手札・マナゾーン・山札の種別が未確認です")
    if not selected_element_type_verified:
        return stop(DecisionStatus.UNKNOWN, "選択カードが公式定義上のエレメント種別であることを確認できません")
    if not isinstance(opponent_id, str) or not opponent_id.strip():
        return stop(DecisionStatus.UNKNOWN, "能力の対象となる相手プレイヤーを確認できません")
    ids = (
        selected_element_instance_id,
        selected_hand_instance_id,
        selected_mana_instance_id,
    )
    if any(not isinstance(value, str) or not value.strip() for value in ids):
        return stop(DecisionStatus.UNKNOWN, "選択された物理カードIDが不明です")
    if len(set(ids)) != 3:
        return stop(DecisionStatus.ILLEGAL, "エレメント・手札・マナから異なる3枚を選ぶ必要があります")
    if (not isinstance(bottom_deck_order, tuple)
            or len(bottom_deck_order) != 3
            or any(not isinstance(value, str) for value in bottom_deck_order)
            or set(bottom_deck_order) != {"element", "hand", "mana"}):
        return stop(DecisionStatus.UNKNOWN, "3つのカードを置く順序が正しく指定されていません")
    if not callable(getattr(game_state, "validate_structure", None)):
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態を検証できません")
    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しました")

    zones = {zone.zone_id: zone for zone in game_state.zones}
    if any(not isinstance(value, str) or not value.strip() for value in (
        battle_zone_id, hand_zone_id, mana_zone_id, deck_zone_id,
    )):
        return stop(DecisionStatus.UNKNOWN, "必要なゾーンIDを特定できません")
    if len({battle_zone_id, hand_zone_id, mana_zone_id, deck_zone_id}) != 4:
        return stop(DecisionStatus.UNKNOWN, "各ゾーンIDが重複しています")
    battle = zones.get(battle_zone_id)
    hand = zones.get(hand_zone_id)
    mana = zones.get(mana_zone_id)
    deck = zones.get(deck_zone_id)
    if any(zone is None for zone in (battle, hand, mana, deck)):
        return stop(DecisionStatus.UNKNOWN, "必要なゾーンがゲーム状態に存在しません")
    if hand.owner_id != opponent_id or mana.owner_id != opponent_id or deck.owner_id != opponent_id:
        return stop(DecisionStatus.ILLEGAL, "相手自身の手札・マナゾーン・山札を指定する必要があります")

    locations = {}
    cards = {}
    for zone in game_state.zones:
        for card in zone.cards:
            locations[card.instance_id] = zone.zone_id
            cards[card.instance_id] = card

    expected_locations = (
        (selected_element_instance_id, battle_zone_id),
        (selected_hand_instance_id, hand_zone_id),
        (selected_mana_instance_id, mana_zone_id),
    )
    for instance_id, expected_zone_id in expected_locations:
        card = cards.get(instance_id)
        if card is None or locations.get(instance_id) != expected_zone_id:
            return stop(DecisionStatus.ILLEGAL, "選択カードが指定されたゾーンにありません")
        if card.owner_id != opponent_id:
            return stop(DecisionStatus.ILLEGAL, "選択カードは能力を受ける相手プレイヤー自身のカードである必要があります")

    composition_members = {
        member_id
        for composition in game_state.compositions
        for member_id in composition.component_instance_ids
    }
    if selected_element_instance_id in composition_members:
        return stop(DecisionStatus.UNKNOWN, "複数カード構成エレメントの選択・離脱処理は未確定のため保留します")

    return QuaonGerdoAttackPlan(
        RuleDecision(
            DecisionStatus.LEGAL,
            "相手が選ぶエレメント・手札・マナの3枚と山札下への順序を事前検証しました。カード移動・能力解決は未実装です",
            SOURCE,
        ),
        selected_element_instance_id,
        selected_hand_instance_id,
        selected_mana_instance_id,
        bottom_deck_order,
    )


@dataclass(frozen=True)
class QuaonGerdoAttackResolution:
    decision: RuleDecision
    game_state: object


def resolve_quaon_gerdo_attack_ability(
    game_state,
    *,
    opponent_id: str,
    battle_zone_id: str,
    hand_zone_id: str,
    mana_zone_id: str,
    deck_zone_id: str,
    selected_element_instance_id: str,
    selected_hand_instance_id: str,
    selected_mana_instance_id: str,
    bottom_deck_order: tuple[str, ...],
    attack_trigger_confirmed: bool,
    official_card_text_checked: bool,
    zone_identities_checked: bool,
    selected_element_type_verified: bool,
    effect_resolution_complete: bool,
    destination_rule_checked: bool,
    replacement_effects_checked: bool,
    no_replacement_applies: bool,
) -> QuaonGerdoAttackResolution:
    """Resolve the supported three-ordinary-card case atomically.

    All choices and the order are supplied by the affected opponent. This
    wrapper does not discover triggers, evaluate replacements, or handle
    compositions/attachments; those cases stop without changing the state.
    """
    from .card_resolution import move_three_cards_to_deck_bottom_simultaneously

    def stop(status, reason):
        return QuaonGerdoAttackResolution(RuleDecision(status, reason, SOURCE), game_state)

    if not effect_resolution_complete:
        return stop(DecisionStatus.ILLEGAL, "攻撃時能力の選択・順序決定が完了していません")

    plan = plan_quaon_gerdo_attack_ability(
        game_state,
        opponent_id=opponent_id,
        battle_zone_id=battle_zone_id,
        hand_zone_id=hand_zone_id,
        mana_zone_id=mana_zone_id,
        deck_zone_id=deck_zone_id,
        selected_element_instance_id=selected_element_instance_id,
        selected_hand_instance_id=selected_hand_instance_id,
        selected_mana_instance_id=selected_mana_instance_id,
        bottom_deck_order=bottom_deck_order,
        attack_trigger_confirmed=attack_trigger_confirmed,
        official_card_text_checked=official_card_text_checked,
        zone_identities_checked=zone_identities_checked,
        selected_element_type_verified=selected_element_type_verified,
    )
    if plan.decision.status is not DecisionStatus.LEGAL:
        return QuaonGerdoAttackResolution(plan.decision, game_state)

    role_to_id = {
        "element": selected_element_instance_id,
        "hand": selected_hand_instance_id,
        "mana": selected_mana_instance_id,
    }
    ordered_ids = tuple(role_to_id[role] for role in bottom_deck_order)
    moved = move_three_cards_to_deck_bottom_simultaneously(
        game_state,
        player_id=opponent_id,
        card_source_pairs=(
            (selected_element_instance_id, battle_zone_id),
            (selected_hand_instance_id, hand_zone_id),
            (selected_mana_instance_id, mana_zone_id),
        ),
        deck_zone_id=deck_zone_id,
        bottom_order_card_instance_ids=ordered_ids,
        resolution_complete=True,
        destination_rule_checked=destination_rule_checked,
        movement_authorization_checked=True,
        movement_authorized=True,
        replacement_effects_checked=replacement_effects_checked,
        no_replacement_applies=no_replacement_applies,
        zone_identities_checked=zone_identities_checked,
    )
    return QuaonGerdoAttackResolution(moved.decision, moved.game_state)

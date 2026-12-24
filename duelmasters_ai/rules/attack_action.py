"""Atomic attacker tap integrated with an attack declaration.

Eligibility and the battle-zone identity are supplied only as verified facts;
this action does not infer summoning sickness, attack restrictions, or abilities.
"""
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from .attack_declaration import AttackDeclaration, AttackPhase
from .status import DecisionStatus, RuleDecision

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState

SOURCE = "総合ゲームルール Ver.1.55 506.1-506.2"


@dataclass(frozen=True)
class AttackTapResult:
    decision: RuleDecision
    game_state: "GameState"


def tap_declared_attacker(
    game_state: "GameState",
    declaration: AttackDeclaration,
    *,
    player_id: str,
    battle_zone_id: str,
    attacker_eligibility_verified: bool,
) -> AttackTapResult:
    """Tap the selected attacker once, or leave the complete state unchanged."""
    from duelmasters_ai.game.state import GameState

    def stop(status, reason):
        return AttackTapResult(RuleDecision(status, reason, SOURCE), game_state)

    if declaration.phase is not AttackPhase.DECLARE_TARGET or not declaration.attacker_id:
        return stop(DecisionStatus.UNKNOWN, "攻撃クリーチャーの選択が完了していません")
    if not attacker_eligibility_verified:
        return stop(DecisionStatus.UNKNOWN, "召喚酔い・攻撃制限・能力を含む攻撃可能条件が未確認です")
    if player_id != game_state.active_player_id:
        return stop(DecisionStatus.ILLEGAL, "ターンプレイヤー以外は攻撃宣言できません")
    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")
    zones = {z.zone_id: z for z in game_state.zones}
    zone = zones.get(battle_zone_id)
    if zone is None or zone.owner_id != player_id:
        return stop(DecisionStatus.UNKNOWN, "自分のバトルゾーンを特定できません")
    # A physical component of a multi-card Element is not independently
    # attackable. Until the composition-aware tap procedure is implemented
    # against verified rules, do not silently tap only one component.
    memberships = tuple(
        composition for composition in game_state.compositions
        if declaration.attacker_id in composition.component_instance_ids
    )
    if memberships:
        return stop(
            DecisionStatus.UNKNOWN,
            "複数カード構成エレメントの攻撃タップ処理は未実装です。構成カード1枚だけをタップする誤処理を防ぐため停止しました",
        )
    matches = [c for c in zone.cards if c.instance_id == declaration.attacker_id]
    if len(matches) != 1:
        return stop(DecisionStatus.ILLEGAL, "選択した攻撃クリーチャーが自分のバトルゾーンにいません")
    card = matches[0]
    if card.owner_id != player_id:
        return stop(DecisionStatus.ILLEGAL, "相手のカードでは攻撃できません")
    if card.tapped:
        return stop(DecisionStatus.ILLEGAL, "攻撃クリーチャーは既にタップされています")

    tapped = replace(card, tapped=True)
    updated_zone = replace(
        zone,
        cards=tuple(tapped if c.instance_id == card.instance_id else c for c in zone.cards),
    )
    updated_zones = tuple(updated_zone if z.zone_id == battle_zone_id else z
                          for z in game_state.zones)
    # Preserve composition and attachment state when committing an attack.
    # Reconstructing GameState positionally here silently discarded every
    # state extension added after revision.
    updated = replace(
        game_state,
        zones=updated_zones,
        revision=game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "攻撃宣言後のゲーム状態が不整合です")
    return AttackTapResult(
        RuleDecision(DecisionStatus.LEGAL, "選択した攻撃クリーチャーをタップしました", SOURCE),
        updated,
    )



def tap_declared_quaon_gerdo_attacker(
    game_state: "GameState",
    declaration: AttackDeclaration,
    *,
    player_id: str,
    battle_zone_id: str,
    attacker_eligibility_verified: bool,
) -> AttackTapResult:
    """Tap the verified four-card Quaon Gerdo Element as one attacking creature.

    The declaration identifies the Element by composition_id, not by choosing
    one physical component. All four component cards are tapped atomically;
    a missing, partial, malformed, or already-tapped composition is rejected.
    """
    from duelmasters_ai.game.state import GameState, ZoneKind
    from duelmasters_ai.rules.dimension_cards import (
        QUAON_GERDO_COMBINED_FACE,
        QUAON_GERDO_COMPONENT_PRINTINGS,
    )

    source = SOURCE + " / 総合ゲームルール Ver.1.55 109.2c・823.2a"

    def stop(status, reason):
        return AttackTapResult(RuleDecision(status, reason, source), game_state)

    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")
    if declaration.phase is not AttackPhase.DECLARE_TARGET or not declaration.attacker_id:
        return stop(DecisionStatus.UNKNOWN, "攻撃クリーチャーの選択が完了していません")
    if not attacker_eligibility_verified:
        return stop(DecisionStatus.UNKNOWN, "召喚酔い・攻撃制限・能力を含む攻撃可能条件が未確認です")
    if player_id != game_state.active_player_id:
        return stop(DecisionStatus.ILLEGAL, "ターンプレイヤー以外は攻撃宣言できません")
    if not isinstance(battle_zone_id, str) or not battle_zone_id.strip():
        return stop(DecisionStatus.UNKNOWN, "バトルゾーンIDを特定できません")

    compositions = tuple(
        item for item in game_state.compositions
        if item.composition_id == declaration.attacker_id
    )
    if len(compositions) != 1:
        return stop(DecisionStatus.UNKNOWN, "攻撃宣言の対象が一意なクゥオーン・ゲルド構成ではありません")
    composition = compositions[0]
    if (
        composition.structure_kind != "dimension_super_creature"
        or composition.effective_face_id != QUAON_GERDO_COMBINED_FACE
        or composition.controller_id != player_id
        or len(composition.component_instance_ids) != 4
        or len(set(composition.component_instance_ids)) != 4
    ):
        return stop(DecisionStatus.UNKNOWN, "4枚構成のクゥオーン・ゲルドとして確認できません")

    zones = tuple(zone for zone in game_state.zones if zone.zone_id == battle_zone_id)
    if len(zones) != 1 or zones[0].kind is not ZoneKind.BATTLE:
        return stop(DecisionStatus.UNKNOWN, "指定ゾーンが公式のバトルゾーンであると確認できません")
    battle = zones[0]
    if battle.owner_id not in (None, player_id):
        return stop(DecisionStatus.ILLEGAL, "自分がコントロールするバトルゾーンではありません")
    cards_by_id = {card.instance_id: card for card in battle.cards}
    if not set(composition.component_instance_ids).issubset(cards_by_id):
        return stop(DecisionStatus.UNKNOWN, "合体構成の全物理カードが同じバトルゾーンにありません")

    family_by_printing = {
        printing_id: base_id
        for base_id, _name, alternates in QUAON_GERDO_COMPONENT_PRINTINGS
        for printing_id in (base_id, *alternates)
    }
    component_cards = tuple(
        cards_by_id[instance_id] for instance_id in composition.component_instance_ids
    )
    families = tuple(
        family_by_printing.get(card.card_definition_id) for card in component_cards
    )
    if (
        any(family is None for family in families)
        or len(set(families)) != 4
    ):
        return stop(DecisionStatus.UNKNOWN, "公式指定4種類の物理カードが1枚ずつ揃っていません")
    # Physical ownership is not the same as current control; the verified
    # composition.controller_id is the attack controller for this Element.
    if any(card.tapped for card in component_cards):
        return stop(DecisionStatus.ILLEGAL, "合体エレメントは既にタップされています")

    tapped_by_id = {
        card.instance_id: replace(card, tapped=True)
        for card in component_cards
    }
    updated_battle = replace(
        battle,
        cards=tuple(tapped_by_id.get(card.instance_id, card) for card in battle.cards),
    )
    updated = replace(
        game_state,
        zones=tuple(
            updated_battle if zone.zone_id == battle_zone_id else zone
            for zone in game_state.zones
        ),
        revision=game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "合体クリーチャーの攻撃タップ後に状態不整合が発生しました")
    return AttackTapResult(
        RuleDecision(
            DecisionStatus.LEGAL,
            "4枚構成のクゥオーン・ゲルドを1体のエレメントとして攻撃宣言し、構成する4枚を同時にタップしました",
            source,
        ),
        updated,
    )



def evaluate_quaon_gerdo_attack_target_permission(
    *,
    target_is_player: bool,
    entered_this_turn: bool,
    entered_turn_status_verified: bool,
    other_attack_restrictions_checked: bool,
    other_attack_restrictions_allow: bool,
    normal_attack_eligibility_checked: bool,
    normal_attack_eligibility_allow: bool,
) -> RuleDecision:
    """Apply Quaon Gerdo's printed same-turn player-attack permission.

    The card may attack an opponent player on the turn it enters. This does
    not grant permission to attack creatures that turn and does not override
    other attack restrictions. If it did not enter this turn, ordinary attack
    eligibility remains authoritative.
    """
    source = "公式カード情報《境界主クゥオーン・ゲルド》 / 総合ゲームルール Ver.1.55 506.1-506.2"
    flags = (
        target_is_player, entered_this_turn, entered_turn_status_verified,
        other_attack_restrictions_checked, other_attack_restrictions_allow,
        normal_attack_eligibility_checked, normal_attack_eligibility_allow,
    )
    if any(type(flag) is not bool for flag in flags):
        return RuleDecision(DecisionStatus.UNKNOWN, "攻撃先・召喚ターン・攻撃制限の確認値が不正です", source)
    if not entered_turn_status_verified:
        return RuleDecision(DecisionStatus.UNKNOWN, "召喚したターンかどうかを確認できていません", source)
    if not other_attack_restrictions_checked:
        return RuleDecision(DecisionStatus.UNKNOWN, "カード固有の攻撃制限・攻撃禁止を確認できていません", source)
    if not other_attack_restrictions_allow:
        return RuleDecision(DecisionStatus.ILLEGAL, "別の攻撃制限または禁止効果により攻撃できません", source)
    if entered_this_turn:
        if target_is_player:
            return RuleDecision(
                DecisionStatus.LEGAL,
                "出たターンでも相手プレイヤーを攻撃できるという公式カード能力を適用しました",
                source,
            )
        return RuleDecision(
            DecisionStatus.ILLEGAL,
            "出たターンの攻撃許可は相手プレイヤーへの攻撃に限られ、クリーチャーには攻撃できません",
            source,
        )
    if not normal_attack_eligibility_checked:
        return RuleDecision(DecisionStatus.UNKNOWN, "通常の攻撃可能条件を確認できていません", source)
    if not normal_attack_eligibility_allow:
        return RuleDecision(DecisionStatus.ILLEGAL, "通常の攻撃可能条件を満たしていません", source)
    return RuleDecision(
        DecisionStatus.LEGAL,
        "召喚したターンではないため、通常の攻撃可能条件に従って攻撃できます",
        source,
    )

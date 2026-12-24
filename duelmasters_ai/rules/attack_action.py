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

"""Validate observed attack-target identity before recording a local declaration.

Comprehensive Game Rules Ver.1.55, 506.1a-506.1e.
This is a state-observation/sequence adapter, not authoritative attack legality:
caller eligibility flags do not authorize live GameState mutation.
"""
from dataclasses import dataclass
from typing import TYPE_CHECKING

from duelmasters_ai.game.state import ZoneKind
from .attack_declaration import AttackDeclaration
from .status import DecisionStatus, RuleDecision

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState

SOURCE = "総合ゲームルール Ver.1.55 506.1a-506.1e"


@dataclass(frozen=True)
class AttackTargetResult:
    decision: RuleDecision
    declaration: AttackDeclaration


def declare_target_from_state(
    game_state: "GameState",
    declaration: AttackDeclaration,
    *,
    target_id: str,
    target_is_player: bool,
    target_legality_verified: bool,
    battle_zone_id: str,
) -> AttackTargetResult:
    """Check observed identity; card-target legality still requires audited type evidence."""
    if declaration.phase.value != "declare_target" or not declaration.attacker_id:
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "攻撃クリーチャーが選択されていません", SOURCE),
            declaration,
        )
    if type(target_id) is not str or not target_id.strip() or type(target_is_player) is not bool:
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "攻撃先IDまたは対象種別が不正です", SOURCE),
            declaration,
        )
    if type(target_legality_verified) is not bool or target_legality_verified is not True:
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "攻撃先の適正性が未確認または入力型が不正です", SOURCE),
            declaration,
        )
    if type(battle_zone_id) is not str or not battle_zone_id.strip():
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "バトルゾーンIDが不正です", SOURCE),
            declaration,
        )
    if game_state.validate_structure():
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています", SOURCE),
            declaration,
        )

    active_player_id = game_state.active_player_id
    zones = {z.zone_id: z for z in game_state.zones}
    attacker_zone = zones.get(battle_zone_id)
    if (
        attacker_zone is None
        or attacker_zone.kind is not ZoneKind.BATTLE
        or attacker_zone.owner_id != active_player_id
    ):
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "攻撃クリーチャーの所有者に対応するバトルゾーンがありません", SOURCE),
            declaration,
        )
    attackers = [c for c in attacker_zone.cards if c.instance_id == declaration.attacker_id]
    if (
        len(attackers) != 1
        or attackers[0].owner_id != active_player_id
        or not attackers[0].tapped
    ):
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "選択した攻撃クリーチャーの所有者またはタップ状態が一致しません", SOURCE),
            declaration,
        )

    if target_is_player:
        player_ids = {p.player_id for p in game_state.players}
        if target_id not in player_ids or target_id == active_player_id:
            return AttackTargetResult(
                RuleDecision(DecisionStatus.UNKNOWN, "攻撃先プレイヤーが存在しないか自分自身です", SOURCE),
                declaration,
            )
    else:
        target_matches = [
            (zone, card)
            for zone in game_state.zones
            if zone.kind is ZoneKind.BATTLE
            for card in zone.cards
            if card.instance_id == target_id
        ]
        if (
            len(target_matches) != 1
            or target_matches[0][1].owner_id == active_player_id
            or target_matches[0][0].owner_id != target_matches[0][1].owner_id
            or not target_matches[0][1].tapped
        ):
            return AttackTargetResult(
                RuleDecision(DecisionStatus.UNKNOWN, "攻撃先は相手のバトルゾーンにある一意なタップ状態のカードではありません", SOURCE),
                declaration,
            )
        # CardInstance stores identity and orientation, not authoritative card type.
        # A tapped permanent is not necessarily a creature; do not infer 506.1e legality.
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "攻撃先カードがクリーチャーであることを監査済み特性評価で確認できません", SOURCE),
            declaration,
        )

    next_declaration, decision = declaration.declare_target(
        target_id, target_is_player=target_is_player,
        target_legality_verified=True, attacker_tapped=True,
    )
    return AttackTargetResult(decision, next_declaration)

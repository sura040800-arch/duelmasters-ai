"""Commit an attack target only after the selected attacker is tapped in state."""
from dataclasses import dataclass
from typing import TYPE_CHECKING

from duelmasters_ai.game.state import ZoneKind

from .attack_declaration import AttackDeclaration
from .status import DecisionStatus, RuleDecision

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState

SOURCE = "総合ゲームルール Ver.1.55 403.1; 506.1a, 506.1c, 506.1e"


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
    """Derive tapped status from GameState instead of trusting a caller boolean."""
    if declaration.phase.value != "declare_target" or not declaration.attacker_id:
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "攻撃クリーチャーが選択されていません", SOURCE),
            declaration,
        )
    if (type(target_legality_verified) is not bool or target_legality_verified is not True
            or type(target_is_player) is not bool
            or not isinstance(target_id, str) or not target_id.strip()
            or not isinstance(battle_zone_id, str) or not battle_zone_id.strip()):
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "攻撃先の適正性が未確認です", SOURCE),
            declaration,
        )
    if game_state.validate_structure():
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています", SOURCE),
            declaration,
        )
    zones = {z.zone_id: z for z in game_state.zones}
    zone = zones.get(battle_zone_id)
    if zone is None:
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "攻撃クリーチャーのバトルゾーンがありません", SOURCE),
            declaration,
        )
    if zone.kind is not ZoneKind.BATTLE:
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "攻撃クリーチャーの所属先が公式バトルゾーンではありません", SOURCE),
            declaration,
        )
    matches = [c for c in zone.cards if c.instance_id == declaration.attacker_id]
    if len(matches) != 1 or not matches[0].tapped:
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "選択した攻撃クリーチャーが実際にタップされていません", SOURCE),
            declaration,
        )
    next_declaration, decision = declaration.declare_target(
        target_id, target_is_player=target_is_player,
        target_legality_verified=True, attacker_tapped=True,
    )
    return AttackTargetResult(decision, next_declaration)

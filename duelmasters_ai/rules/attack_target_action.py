"""Commit an attack target only after the selected attacker is tapped in state."""
from dataclasses import dataclass

from duelmasters_ai.game.state import GameState, ZoneKind

from .attack_declaration import AttackDeclaration
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ルール Ver.1.55 403.1; 505.2; 506.1a, 506.1c, 506.1e"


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
    """Check observable facts, but never treat a caller boolean as rule evidence."""
    if not isinstance(declaration, AttackDeclaration):
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "攻撃宣言データの型が不正です", SOURCE),
            declaration,
        )
    if (getattr(declaration.phase, "value", None) != "declare_target"
            or not isinstance(declaration.attacker_id, str)
            or not declaration.attacker_id.strip()):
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
    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "ゲーム状態の型または構造検査に失敗しています", SOURCE),
            declaration,
        )
    zones = {z.zone_id: z for z in game_state.zones}
    zone = zones.get(battle_zone_id)
    if zone is None or zone.kind is not ZoneKind.BATTLE:
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "攻撃クリーチャーの所属先が公式バトルゾーンではありません", SOURCE),
            declaration,
        )
    if zone.owner_id != game_state.active_player_id:
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "攻撃クリーチャーがターンプレイヤーのバトルゾーンにいません", SOURCE),
            declaration,
        )
    matches = [c for c in zone.cards if c.instance_id == declaration.attacker_id]
    if len(matches) != 1 or not matches[0].tapped:
        return AttackTargetResult(
            RuleDecision(DecisionStatus.UNKNOWN, "選択した攻撃クリーチャーが実際にタップされていません", SOURCE),
            declaration,
        )
    if target_is_player:
        player_ids = {p.player_id for p in game_state.players}
        if target_id not in player_ids or target_id == game_state.active_player_id:
            return AttackTargetResult(
                RuleDecision(DecisionStatus.UNKNOWN, "攻撃先プレイヤーが対戦相手として特定できません", SOURCE),
                declaration,
            )
    else:
        # Ver.1.55 506.1e permits a creature target only when it is an
        # opponent's tapped creature in the battle zone. This observation is
        # necessary but does not replace the audited attack-legality evidence.
        target_matches = [
            (candidate_zone, card)
            for candidate_zone in game_state.zones
            if candidate_zone.kind is ZoneKind.BATTLE
            for card in candidate_zone.cards
            if card.instance_id == target_id
        ]
        if (len(target_matches) != 1
                or target_matches[0][0].owner_id == game_state.active_player_id
                or not target_matches[0][1].tapped):
            return AttackTargetResult(
                RuleDecision(DecisionStatus.UNKNOWN, "攻撃先は相手のタップ状態クリーチャーとして確認できません", SOURCE),
                declaration,
            )

    # State-observable checks do not establish all attack legality. Until the
    # integration-owned audited attack evaluator issues typed, state/event-bound
    # evidence, a caller's target_legality_verified=True cannot authorize DECLARED.
    return AttackTargetResult(
        RuleDecision(DecisionStatus.UNKNOWN, "正式な攻撃先合法性の評価証拠が未接続です", SOURCE),
        declaration,
    )

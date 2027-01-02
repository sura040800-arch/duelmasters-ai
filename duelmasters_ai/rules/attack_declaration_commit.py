"""Evidence-gated attack declaration transition (Ver.1.55 105.3, 506.1a-c, 506.1e).

The live GameState supplies identity and zone facts. An audited shared evaluator
must supply the one-use receipt for all card-specific restrictions and effects.
No caller boolean or caller-supplied power/text fact can authorize this commit.
"""
from dataclasses import replace

from duelmasters_ai.game.state import GameState, ZoneKind
from .status import DecisionStatus, RuleDecision

_SOURCE = "総合ゲームルール Ver.1.55 105.3 / 506.1a / 506.1c / 506.1e"
_RULE_CLAUSES = ("105.3", "506.1a", "506.1c", "506.1e")


def commit_verified_attack_declaration(
    game_state: GameState,
    *,
    attacker_instance_id: str,
    target_player_id: str | None = None,
    target_card_instance_id: str | None = None,
    execution_id: str,
    event_id: str,
    parent_event_id: str | None = None,
    receipt,
    issuer,
) -> tuple[GameState, RuleDecision]:
    """Consume exact ATTACK_DECLARATION evidence, then tap the attacker atomically.

    Supported target shapes are an opposing player or an opposing tapped
    creature already observed in a battle zone. Card-specific attack
    restrictions, continuous effects, and special target rules remain the
    responsibility of the audited evaluator. If shared evidence is not
    available or does not match, the original state is returned unchanged.
    """
    def stop(status: DecisionStatus, reason: str):
        return game_state, RuleDecision(status, reason, _SOURCE)

    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "攻撃宣言前のGameState構造を検証できません")
    if (
        type(attacker_instance_id) is not str or not attacker_instance_id.strip()
        or type(execution_id) is not str or not execution_id.strip()
        or type(event_id) is not str or not event_id.strip()
        or (parent_event_id is not None and (
            type(parent_event_id) is not str or not parent_event_id.strip()
        ))
    ):
        return stop(DecisionStatus.UNKNOWN, "攻撃者・実行ID・イベントIDが不正です")
    if (target_player_id is None) == (target_card_instance_id is None):
        return stop(DecisionStatus.UNKNOWN, "攻撃先はプレイヤーかカードのどちらか一方で指定してください")
    if target_player_id is not None and (
        type(target_player_id) is not str or not target_player_id.strip()
    ):
        return stop(DecisionStatus.UNKNOWN, "攻撃先プレイヤーIDが不正です")
    if target_card_instance_id is not None and (
        type(target_card_instance_id) is not str or not target_card_instance_id.strip()
    ):
        return stop(DecisionStatus.UNKNOWN, "攻撃先カードIDが不正です")

    players = {player.player_id for player in game_state.players}
    if len(players) != 2 or game_state.active_player_id not in players:
        return stop(DecisionStatus.UNKNOWN, "二人対戦のターン・プレイヤーを一意に確認できません")
    attacker_locations = [
        (zone, card) for zone in game_state.zones for card in zone.cards
        if card.instance_id == attacker_instance_id
    ]
    if len(attacker_locations) != 1:
        return stop(DecisionStatus.UNKNOWN, "攻撃者の物理カード位置を一意に確認できません")
    attacker_zone, attacker = attacker_locations[0]
    if attacker_zone.kind is not ZoneKind.BATTLE:
        return stop(DecisionStatus.ILLEGAL, "攻撃者がバトルゾーンに存在しません")
    if attacker.owner_id != game_state.active_player_id:
        return stop(DecisionStatus.ILLEGAL, "攻撃者がターン・プレイヤーのカードではありません")
    if attacker.tapped:
        return stop(DecisionStatus.ILLEGAL, "攻撃者が既にタップされています")
    if attacker.physical_orientation != "vertical":
        return stop(DecisionStatus.UNKNOWN, "攻撃者の位相情報が整合していません")
    if type(attacker.current_face_id) is not str or not attacker.current_face_id.strip():
        return stop(DecisionStatus.UNKNOWN, "攻撃者の実効カード面を特定できません")

    opponent_id = next(player_id for player_id in players if player_id != attacker.owner_id)
    if target_player_id is not None:
        if target_player_id != opponent_id:
            return stop(DecisionStatus.ILLEGAL, "攻撃先プレイヤーが対戦相手ではありません")
        target = None
        target_zone = None
    else:
        target_locations = [
            (zone, card) for zone in game_state.zones for card in zone.cards
            if card.instance_id == target_card_instance_id
        ]
        if len(target_locations) != 1:
            return stop(DecisionStatus.UNKNOWN, "攻撃先カードの物理位置を一意に確認できません")
        target_zone, target = target_locations[0]
        if target_zone.kind is not ZoneKind.BATTLE or target.owner_id != opponent_id:
            return stop(DecisionStatus.ILLEGAL, "攻撃先カードが対戦相手のバトルゾーンにありません")
        if not target.tapped:
            return stop(DecisionStatus.ILLEGAL, "攻撃先クリーチャーがタップされていません")
        if type(target.current_face_id) is not str or not target.current_face_id.strip():
            return stop(DecisionStatus.UNKNOWN, "攻撃対象の実効カード面を特定できません")

    game_id = getattr(game_state, "game_id", None)
    if type(game_id) is not str or not game_id.strip():
        return stop(DecisionStatus.UNKNOWN, "GameStateに信頼できるgame_idがありません")
    try:
        from .evidence import (
            OFFICIAL_RULE_VERSION,
            EvidenceActionKind,
            EvidenceBinding,
            EvidenceIssuer,
            EvidenceTarget,
            EvidenceTargetKind,
        )
    except ImportError:
        return stop(DecisionStatus.UNKNOWN, "共有EvidenceIssuerがこのブランチで利用できません")
    if not isinstance(issuer, EvidenceIssuer):
        return stop(DecisionStatus.UNKNOWN, "共有EvidenceIssuerが注入されていません")

    try:
        if target_player_id is not None:
            evidence_target = EvidenceTarget(
                kind=EvidenceTargetKind.PLAYER, player_id=target_player_id
            )
        else:
            evidence_target = EvidenceTarget(
                kind=EvidenceTargetKind.CARD_INSTANCE,
                card_instance_id=target.instance_id,
                zone_id=target_zone.zone_id,
                effective_face_id=target.current_face_id,
            )
        expected = EvidenceBinding(
            game_id=game_id,
            state_revision=game_state.revision,
            player_id=attacker.owner_id,
            card_instance_id=attacker.instance_id,
            card_definition_id=attacker.card_definition_id,
            execution_id=execution_id,
            event_id=event_id,
            parent_event_id=parent_event_id,
            action_kind=EvidenceActionKind.ATTACK_DECLARATION,
            source_zone_id=attacker_zone.zone_id,
            effective_face_id=attacker.current_face_id,
            rule_version=OFFICIAL_RULE_VERSION,
            rule_clauses=_RULE_CLAUSES,
            attack_target=evidence_target,
        )
    except (AttributeError, TypeError, ValueError):
        return stop(DecisionStatus.UNKNOWN, "攻撃宣言の期待バインディングを構築できません")

    try:
        decision = issuer.consume(receipt, expected)
    except Exception:
        return stop(DecisionStatus.UNKNOWN, "共有EvidenceIssuerの証拠消費に失敗しました")
    if not isinstance(decision, RuleDecision) or decision.status is not DecisionStatus.LEGAL:
        return stop(DecisionStatus.UNKNOWN, "共有EvidenceIssuerから有効なLEGAL判定を取得できません")

    updated_zone = replace(
        attacker_zone,
        cards=tuple(
            replace(card, tapped=True, physical_orientation="horizontal")
            if card.instance_id == attacker.instance_id else card
            for card in attacker_zone.cards
        ),
    )
    updated = replace(
        game_state,
        zones=tuple(
            updated_zone if zone.zone_id == attacker_zone.zone_id else zone
            for zone in game_state.zones
        ),
        revision=game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "攻撃宣言後のGameState構造を検証できません")
    return updated, RuleDecision(
        DecisionStatus.LEGAL,
        "一致する一回限りの攻撃宣言証拠を消費し、攻撃クリーチャーをタップしました",
        _SOURCE,
    )

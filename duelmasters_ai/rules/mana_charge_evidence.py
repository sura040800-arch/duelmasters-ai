"""Production consumer seam for ordinary MANA_CHARGE receipts.

The shared integration issuer remains the only authorization authority.
Shared types are imported lazily because PR #85 is not yet part of this
branch's base. Until those exact shared types are available, this seam
returns UNKNOWN without changing GameState.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from duelmasters_ai.game.state import GameState, ZoneKind
from .mana_charge import ManaChargeResult, _apply_verified_mana_charge_transition
from .status import DecisionStatus, RuleDecision

if TYPE_CHECKING:
    from .evidence import EvidenceIssuer, RuleEvidence

_RULE_CLAUSES = ("503.1", "405.1", "106.2a", "106.2b", "106.2c")
_SOURCE = "総合ゲームルール Ver.1.55 503.1, 405.1, 106.2a-106.2c"


def consume_mana_charge_receipt(
    game_state: GameState,
    *,
    issuer: EvidenceIssuer,
    receipt: RuleEvidence | None,
    player_id: str,
    hand_zone_id: str,
    mana_zone_id: str,
    card_instance_id: str,
    execution_id: str,
    event_id: str,
) -> ManaChargeResult:
    """Consume exact live-state-bound evidence, then apply ordinary charge.

    Card characteristics and placement results are read only from an opaque
    receipt accepted by the shared issuer. Live state supplies game/revision,
    player, physical card, effective face and source/destination zones.
    """
    def stop(reason: str) -> ManaChargeResult:
        return ManaChargeResult(
            RuleDecision(DecisionStatus.UNKNOWN, reason, _SOURCE), game_state
        )

    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return stop("ライブGameStateを検証できません")
    try:
        from .evidence import (
            OFFICIAL_RULE_VERSION,
            EvidenceActionKind,
            EvidenceBinding,
            EvidenceIssuer as SharedEvidenceIssuer,
            EvidencePlacementOutcome,
            RuleEvidence as SharedRuleEvidence,
        )
    except ImportError:
        return stop("共有EvidenceIssuer型が現在のPR基点に存在しません")

    if (
        not isinstance(issuer, SharedEvidenceIssuer)
        or not isinstance(receipt, SharedRuleEvidence)
        or not all(
            isinstance(value, str) and value.strip()
            for value in (
                player_id, hand_zone_id, mana_zone_id, card_instance_id,
                execution_id, event_id,
            )
        )
    ):
        return stop("MANA_CHARGE証拠または実行識別子を検証できません")

    zones = {zone.zone_id: zone for zone in game_state.zones}
    hand, mana = zones.get(hand_zone_id), zones.get(mana_zone_id)
    if (
        hand is None or mana is None
        or hand.kind is not ZoneKind.HAND or mana.kind is not ZoneKind.MANA
        or hand.owner_id != player_id or mana.owner_id != player_id
    ):
        return stop("ライブ状態から本人の手札・マナゾーンを特定できません")
    matches = [card for card in hand.cards if card.instance_id == card_instance_id]
    if len(matches) != 1:
        return stop("対象の物理カードが手札内で一意ではありません")
    card = matches[0]
    if card.owner_id != player_id:
        return stop("対象の物理カード所有者が一致しません")

    issued_binding = getattr(receipt, "binding", None)
    if not isinstance(issued_binding, EvidenceBinding):
        return stop("共有発行器の正規バインディングではありません")
    if (
        issued_binding.action_kind is not EvidenceActionKind.MANA_CHARGE
        or issued_binding.placement_outcome is not EvidencePlacementOutcome.NO_REPLACEMENT
        or issued_binding.placement_effect_ids
        or not isinstance(issued_binding.whole_card_civilizations, tuple)
    ):
        return stop("置換効果または未対応のカード配置証拠です")

    try:
        expected = EvidenceBinding(
            game_id=game_state.game_id,
            state_revision=game_state.revision,
            player_id=player_id,
            card_instance_id=card_instance_id,
            execution_id=execution_id,
            event_id=event_id,
            action_kind=EvidenceActionKind.MANA_CHARGE,
            source_zone_id=hand_zone_id,
            effective_face_id=card.current_face_id,
            rule_version=OFFICIAL_RULE_VERSION,
            rule_clauses=_RULE_CLAUSES,
            destination_zone_id=mana_zone_id,
            whole_card_civilizations=issued_binding.whole_card_civilizations,
            placement_outcome=EvidencePlacementOutcome.NO_REPLACEMENT,
            placement_effect_ids=(),
        )
    except (TypeError, ValueError):
        return stop("期待するMANA_CHARGEバインディングを構築できません")

    decision = issuer.consume(receipt, expected)
    if decision.status is not DecisionStatus.LEGAL:
        return stop("共有EvidenceIssuerがMANA_CHARGE証拠を承認・消費しませんでした")

    return _apply_verified_mana_charge_transition(
        game_state,
        player_id=player_id,
        hand_zone_id=hand_zone_id,
        mana_zone_id=mana_zone_id,
        card_instance_id=card_instance_id,
        whole_card_civilizations=issued_binding.whole_card_civilizations,
        placement_effect_ids=(),
    )

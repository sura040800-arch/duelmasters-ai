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
            EvidenceActionKind,
            EvidenceIssuer as SharedEvidenceIssuer,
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

    # The shared contract currently has no trusted live-card-to-printing
    # resolver. In particular, receipt.binding.whole_card_civilizations is
    # issuer output, not an independent fact from live GameState. Never copy
    # it into expected_binding or use it to choose the physical transition.
    # Keep this consumer seam inert until integration exports the resolver and
    # MANA_CHARGE evaluator contract; do not consume a receipt speculatively.
    return stop(
        "信頼済み物理印刷Resolverと独立したカード全体文明情報が未提供のため、"
        "期待バインディングをライブ状態から再構築できません"
    )

    return _apply_verified_mana_charge_transition(
        game_state,
        player_id=player_id,
        hand_zone_id=hand_zone_id,
        mana_zone_id=mana_zone_id,
        card_instance_id=card_instance_id,
        whole_card_civilizations=issued_binding.whole_card_civilizations,
        placement_effect_ids=(),
    )

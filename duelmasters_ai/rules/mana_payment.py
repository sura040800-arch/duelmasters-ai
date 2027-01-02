"""Baseline validation and immutable state update for mana cost payment.

Official Comprehensive Game Rules Ver.1.55: 105.3-105.4a, 107.2,
112.2a-112.2c. Only one-mana-per-card sources are supported here.
Cost modifiers, replacement effects, special mana production, and card-specific
payment instructions must be resolved before calling this function.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState
from .status import DecisionStatus, RuleDecision


@dataclass(frozen=True)
class ManaSourceFacts:
    card_instance_id: str
    civilizations: tuple[str, ...]
    tapped: bool
    mana_value: int = 1


@dataclass(frozen=True)
class ManaPaymentResult:
    decision: RuleDecision
    game_state: GameState
    paid_card_ids: tuple[str, ...] = ()


def pay_mana_cost(
    game_state: GameState,
    *,
    player_id: str,
    mana_zone_id: str,
    required_civilizations: tuple[str, ...],
    effective_cost: int,
    sources: tuple[ManaSourceFacts, ...],
    selected_card_ids: tuple[str, ...],
    assigned_civilizations: tuple[tuple[str, str], ...],
    payment_effects_checked: bool,
) -> ManaPaymentResult:
    """Production entry point; caller facts cannot authorize a mana payment.

    Until an integration-owned MANA_PAYMENT evaluator issues a state-bound
    one-use receipt, this public function must preserve the exact input state.
    The deterministic physical tap transition is isolated in the private
    post-evaluation primitive below and is not called from this entry point.
    """
    source = "総合ゲームルール Ver.1.55 105.3-105.4a, 107.2, 112.2a-112.2c"
    return ManaPaymentResult(
        RuleDecision(
            DecisionStatus.UNKNOWN,
            "共有EvidenceIssuerの監査済みMANA_PAYMENT証拠が未接続のため、呼び出し側のコスト・文明・カード選択では支払えません",
            source,
        ),
        game_state,
    )
def _apply_verified_mana_payment_transition(
    game_state: GameState,
    *,
    player_id: str,
    mana_zone_id: str,
    selected_card_ids: tuple[str, ...],
) -> ManaPaymentResult:
    """Apply only the physical tap transition after an audited payment decision.

    This primitive is deliberately not called by pay_mana_cost or any public
    production entry point. The test-local adapter exercises the deterministic
    state transition only; fixture facts are not authorization.

    Ver.1.55 105.3-105.4a and 112.2a-112.2c: tap the exact physical mana
    sources selected by the already-completed trusted payment evaluation.
    """
    from duelmasters_ai.game.state import GameState, ZoneKind

    source = "総合ゲームルール Ver.1.55 105.3-105.4a, 107.2, 112.2a-112.2c"

    def stop(reason: str) -> ManaPaymentResult:
        return ManaPaymentResult(
            RuleDecision(DecisionStatus.UNKNOWN, reason, source), game_state
        )

    if not isinstance(game_state, GameState) or game_state.validate_structure():
        return stop("支払い遷移前のGameStateを検証できません")
    if not isinstance(player_id, str) or not player_id.strip():
        return stop("支払いプレイヤーIDが不正です")
    if not isinstance(mana_zone_id, str) or not mana_zone_id.strip():
        return stop("マナゾーンIDが不正です")
    if (
        not isinstance(selected_card_ids, tuple)
        or not selected_card_ids
        or any(not isinstance(card_id, str) or not card_id.strip()
               for card_id in selected_card_ids)
        or len(selected_card_ids) != len(set(selected_card_ids))
    ):
        return stop("支払い物理カードIDが空・不正・重複しています")

    zones = {zone.zone_id: zone for zone in game_state.zones}
    mana = zones.get(mana_zone_id)
    if mana is None or mana.kind is not ZoneKind.MANA:
        return stop("公式マナゾーンを特定できません")
    if mana.owner_id != player_id:
        return stop("マナゾーンの所有者が一致しません")

    cards = {card.instance_id: card for card in mana.cards}
    if not set(selected_card_ids).issubset(cards):
        return stop("支払い対象の物理カードがマナゾーンにありません")
    if any(cards[card_id].owner_id != player_id for card_id in selected_card_ids):
        return stop("支払い対象カードの所有者が一致しません")
    if any(cards[card_id].tapped for card_id in selected_card_ids):
        return stop("タップ済みの物理カードは支払いに使用できません")

    selected = set(selected_card_ids)
    new_mana_cards = tuple(
        replace(card, tapped=True) if card.instance_id in selected else card
        for card in mana.cards
    )
    updated_mana = replace(mana, cards=new_mana_cards)
    updated = replace(
        game_state,
        zones=tuple(
            updated_mana if zone.zone_id == mana_zone_id else zone
            for zone in game_state.zones
        ),
        revision=game_state.revision + 1,
    )
    if updated.validate_structure():
        return stop("支払い後のGameStateが不整合です")

    # Verify the exact physical payment commit: only the selected mana cards
    # may change phase, every selected instance remains exactly once, and
    # unrelated zones plus all card-definition/owner identities are preserved.
    updated_zones = {zone.zone_id: zone for zone in updated.zones}
    updated_mana = updated_zones.get(mana_zone_id)
    if updated_mana is None:
        return stop("支払い後のマナゾーンを再確認できません")
    before_mana = {card.instance_id: card for card in mana.cards}
    after_mana = {card.instance_id: card for card in updated_mana.cards}
    if set(before_mana) != set(after_mana):
        return stop("支払いによってマナゾーン内の物理カード集合が変化しました")
    for card_id, before in before_mana.items():
        after = after_mana[card_id]
        expected_tapped = True if card_id in selected else before.tapped
        if (
            after.instance_id != before.instance_id
            or after.card_definition_id != before.card_definition_id
            or after.owner_id != before.owner_id
            or after.current_face_id != before.current_face_id
            or after.physical_orientation != before.physical_orientation
            or after.tapped is not expected_tapped
        ):
            return stop("支払い後の物理カード同一性またはタップ状態が不正です")
    for zone in game_state.zones:
        if zone.zone_id == mana_zone_id:
            continue
        if updated_zones.get(zone.zone_id) != zone:
            return stop("支払い対象外ゾーンが変更されています")
    if updated.revision != game_state.revision + 1:
        return stop("マナ支払いのrevision増分が不正です")

    return ManaPaymentResult(
        RuleDecision(
            DecisionStatus.LEGAL,
            "監査済み支払い評価後の物理マナカードタップ遷移を適用しました",
            source,
        ),
        updated,
        selected_card_ids,
    )

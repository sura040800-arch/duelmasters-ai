"""Non-authoritative mana-payment gate.

Official Comprehensive Game Rules Ver.1.55 (2026-12-18):
105.3-105.4a, 107.2, 112.2a-112.2c.

This module deliberately cannot authorize payment until the integration-owned
601.1 cost/effect resolver provides trusted, typed, state-bound, one-use
provenance. Caller-supplied cost values and booleans are never proof.
"""
from __future__ import annotations

from dataclasses import dataclass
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
    """Fail closed until authoritative cost/effect provenance is available.

    The parameters remain temporarily for call-site compatibility only.
    None of them can establish that official cost and replacement-effect
    processing occurred. No state transition is performed on this path.
    """
    source = (
        "総合ゲームルール Ver.1.55 105.3-105.4a, 107.2, "
        "112.2a-112.2c, 601.1a-601.1g"
    )
    return ManaPaymentResult(
        RuleDecision(
            DecisionStatus.UNKNOWN,
            "信頼できるコスト・効果解決の証明がないため、マナ支払いを確定できません",
            source,
        ),
        game_state,
    )

"""Fail-closed main-step resolution pending the shared trusted receipt.

Official basis: Comprehensive Game Rules Ver.1.55, 601.1f-601.1g,
301.2 and 302.2. This adapter does not interpret card text or effects.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState
    from .card_execution import CardExecution

from .status import DecisionStatus, RuleDecision


@dataclass(frozen=True)
class MainStepResolutionResult:
    decision: RuleDecision
    game_state: GameState
    execution: CardExecution | None = None


def resolve_paid_main_step_card(
    game_state: GameState,
    execution: CardExecution,
    *,
    card_kind: str,
    card_kind_checked: bool,
    required_actions_checked: bool,
    required_actions_done: bool,
    summon_completed: bool,
    spell_text_processed_in_order: bool,
    battle_zone_id: str,
    graveyard_zone_id: str,
    replacement_effects_checked: bool,
    movement_authorization_checked: bool,
    movement_authorized: bool,
    creature_enters_tapped: bool,
) -> MainStepResolutionResult:
    source = "総合ゲームルール Ver.1.55 601.1f-601.1g, 301.2, 302.2"
    return MainStepResolutionResult(
        RuleDecision(
            DecisionStatus.UNKNOWN,
            "共有発行器の一回限りの実行・移動証拠が未接続です。呼び出し側の完了フラグではカードを移動できません",
            source,
        ),
        game_state,
        execution,
    )

"""Turn-step-gated mana charge action.

This is a fail-closed integration boundary for the ordinary mana-charge action only.
It checks the turn cursor and active player. Until authoritative card-characteristic,
placement-effect, and charge-limit provenance is available, it returns UNKNOWN
without moving the card. Caller booleans and counts are not proof.
"""
from __future__ import annotations

from dataclasses import dataclass

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState
    from duelmasters_ai.game.turn import TurnCursor
from .status import DecisionStatus, RuleDecision


@dataclass(frozen=True)
class ManaChargeActionResult:
    decision: RuleDecision
    game_state: GameState
    charges_made: int


def execute_mana_charge_action(
    game_state: GameState,
    turn: TurnCursor,
    *,
    player_id: str,
    hand_zone_id: str,
    mana_zone_id: str,
    card_instance_id: str,
    charges_made: int,
    allowed_charges: int,
    civilization_count: int | None,
    card_civilizations_checked: bool,
    placement_effects_checked: bool,
) -> ManaChargeActionResult:
    """Execute one ordinary charge only during the active player's charge step."""
    from duelmasters_ai.game.turn import TurnStep

    source = "総合ゲームルール Ver.1.55 500.1, 503.1-503.2"

    def stop(status: DecisionStatus, reason: str) -> ManaChargeActionResult:
        return ManaChargeActionResult(RuleDecision(status, reason, source),
                                      game_state, charges_made)

    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")
    if turn.step is not TurnStep.MANA_CHARGE:
        return stop(DecisionStatus.ILLEGAL, "マナチャージステップ以外では通常のマナチャージを実行できません")
    if turn.active_player_id != game_state.active_player_id:
        return stop(DecisionStatus.UNKNOWN, "ターンカーソルとゲーム状態のターンプレイヤーが一致しません")
    if player_id != turn.active_player_id:
        return stop(DecisionStatus.ILLEGAL, "ターンプレイヤー以外は通常のマナチャージを行えません")
    # Caller booleans/counts are acknowledgements, not provenance. The current
    # architecture has no authoritative card-characteristics/placement-effect
    # issuer bound to this state and turn, so the live action must not move a card.
    return stop(
        DecisionStatus.UNKNOWN,
        "公式カード特性・置き方への効果・チャージ可能回数を、この状態とカードに束縛した信頼できる証明がありません",
    )

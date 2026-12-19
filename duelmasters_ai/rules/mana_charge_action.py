"""Turn-step-gated mana charge action.

This is an integration boundary for the ordinary mana-charge action only.
It checks the turn cursor and active player, then delegates the actual
immutable zone move to the Ver.1.54 baseline implementation. It does not
infer replacement effects, card identity, or civilization classification.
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
    from .mana_charge import perform_mana_charge

    source = "総合ゲームルール Ver.1.54 500.1, 503.1-503.2"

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
    if not card_civilizations_checked or civilization_count is None or civilization_count < 0:
        return stop(DecisionStatus.UNKNOWN, "カード全体の文明数を公式カード情報から確認できていません")
    if charges_made < 0 or allowed_charges < 0:
        return stop(DecisionStatus.UNKNOWN, "マナチャージ回数が不正です")

    moved = perform_mana_charge(
        game_state,
        player_id=player_id,
        hand_zone_id=hand_zone_id,
        mana_zone_id=mana_zone_id,
        card_instance_id=card_instance_id,
        charges_already_made=charges_made,
        allowed_charges_this_step=allowed_charges,
        is_multicolor_card=civilization_count > 1,
        placement_effects_checked=placement_effects_checked,
    )
    if moved.decision.status is not DecisionStatus.LEGAL:
        return ManaChargeActionResult(moved.decision, game_state, charges_made)
    return ManaChargeActionResult(
        RuleDecision(DecisionStatus.LEGAL,
                     "マナチャージステップ中の通常チャージを実行しました",
                     source + "; " + (moved.decision.rule_reference or "")),
        moved.game_state,
        charges_made + 1,
    )

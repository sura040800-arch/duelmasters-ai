"""Main-step integration for ordinary card declaration and mana payment.

This executes only the verified baseline payment portion of 601.1. It does not
interpret card text, discover replacement effects, or resolve the card's effect.
The returned execution is ready for the separately verified pre-execution /
effect-resolution stages.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState
    from duelmasters_ai.game.turn import TurnCursor

from .card_execution import (
    CardExecution, declare_card_execution, mark_civilizations_paid,
    determine_execution_cost, mark_execution_mana_paid,
)
from .mana_payment import ManaSourceFacts, pay_mana_cost
from .status import DecisionStatus, RuleDecision


@dataclass(frozen=True)
class MainStepPaymentResult:
    decision: RuleDecision
    game_state: GameState
    execution: CardExecution | None = None
    paid_card_ids: tuple[str, ...] = ()


def execute_main_step_payment(
    game_state: GameState,
    turn: TurnCursor,
    *,
    player_id: str,
    card_instance_id: str,
    source_zone_id: str,
    mana_zone_id: str,
    prohibited: bool,
    alternative_cost_payable: bool,
    cost_effects_checked: bool,
    required_civilizations: tuple[str, ...],
    effective_cost: int,
    cost_modifiers_checked: bool,
    sources: tuple[ManaSourceFacts, ...],
    selected_mana_card_ids: tuple[str, ...],
    assigned_civilizations: tuple[tuple[str, str], ...],
    payment_effects_checked: bool,
    from_mana_zone: bool = False,
) -> MainStepPaymentResult:
    from duelmasters_ai.game.turn import TurnStep

    source = "総合ゲームルール Ver.1.55 601.1a-601.1g, 105.3-105.4a, 107.1-107.2, 112.2a-112.2c"

    def stop(status: DecisionStatus, reason: str) -> MainStepPaymentResult:
        return MainStepPaymentResult(RuleDecision(status, reason, source), game_state)

    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")
    if turn.step is not TurnStep.MAIN:
        return stop(DecisionStatus.ILLEGAL, "メインステップ以外ではカード実行を宣言できません")
    if turn.active_player_id != game_state.active_player_id or player_id != turn.active_player_id:
        return stop(DecisionStatus.UNKNOWN, "ターンカーソルと実行プレイヤーが一致しません")
    if from_mana_zone:
        if source_zone_id != mana_zone_id:
            return stop(DecisionStatus.UNKNOWN, "マナゾーンから実行するカードの元ゾーン指定が一致しません")
    else:
        zones = {z.zone_id: z for z in game_state.zones}
        hand = zones.get(source_zone_id)
        if hand is None or hand.owner_id != player_id:
            return stop(DecisionStatus.ILLEGAL, "自分の手札ゾーンを特定できません")
        if sum(c.instance_id == card_instance_id for c in hand.cards) != 1:
            return stop(DecisionStatus.ILLEGAL, "実行するカードが手札に1枚存在しません")

    declared = declare_card_execution(
        player_id=player_id, card_instance_id=card_instance_id,
        source_zone_id=source_zone_id, prohibited=prohibited,
        alternative_cost_payable=alternative_cost_payable,
        cost_effects_checked=cost_effects_checked,
        from_mana_zone=from_mana_zone,
    )
    if declared.decision.status is not DecisionStatus.LEGAL:
        return MainStepPaymentResult(declared.decision, game_state)
    execution = declared.execution

    civ_paid = mark_civilizations_paid(execution, payment_verified=True)
    cost = determine_execution_cost(
        civ_paid.execution, effective_cost=effective_cost,
        modifiers_checked=cost_modifiers_checked,
    )
    if cost.decision.status is not DecisionStatus.LEGAL:
        return MainStepPaymentResult(cost.decision, game_state)

    paid = pay_mana_cost(
        game_state, player_id=player_id, mana_zone_id=mana_zone_id,
        required_civilizations=required_civilizations,
        effective_cost=effective_cost, sources=sources,
        selected_card_ids=selected_mana_card_ids,
        assigned_civilizations=assigned_civilizations,
        payment_effects_checked=payment_effects_checked,
    )
    if paid.decision.status is not DecisionStatus.LEGAL:
        return MainStepPaymentResult(paid.decision, game_state)

    marked = mark_execution_mana_paid(
        cost.execution, payment_verified=True, paid_card_ids=paid.paid_card_ids
    )
    if marked.decision.status is not DecisionStatus.LEGAL:
        # Payment was validated before mutation, but a lifecycle inconsistency
        # must never expose a partially committed payment.
        return stop(DecisionStatus.UNKNOWN, "マナ支払い後の実行段階を整合できません")
    return MainStepPaymentResult(
        RuleDecision(DecisionStatus.LEGAL, "メインステップでカードを宣言し、文明・マナコストの支払いを完了しました。カード効果の解決は次段階です", source),
        paid.game_state, marked.execution, paid.paid_card_ids,
    )

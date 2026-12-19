"""Resolve an already-paid ordinary creature or spell from the main step.

This is a strict integration adapter: the caller must supply verified card
kind, summon/effect completion, replacement, and movement-authority facts.
It does not parse printed text or execute card abilities.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState
    from .card_execution import CardExecution

from .card_execution import mark_pre_execution_done, mark_card_executed
from .card_play_resolution import resolve_basic_card_play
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
    source = "総合ゲームルール Ver.1.54 601.1f-601.1g, 301.2, 302.2"

    def stop(status: DecisionStatus, reason: str) -> MainStepResolutionResult:
        return MainStepResolutionResult(RuleDecision(status, reason, source), game_state, execution)

    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")
    if execution.from_mana_zone:
        return stop(DecisionStatus.UNKNOWN, "マナゾーンからのカード実行後処理は未対応です")
    if execution.stage.value != "mana_paid":
        return stop(DecisionStatus.ILLEGAL, "カードの文明・マナ支払いが完了していません")
    if not card_kind_checked:
        return stop(DecisionStatus.UNKNOWN, "カードタイプを公式情報で確認できていません")

    pre = mark_pre_execution_done(
        execution,
        required_actions_checked=required_actions_checked,
        required_actions_done=required_actions_done,
    )
    if pre.decision.status is not DecisionStatus.LEGAL:
        return stop(pre.decision.status, pre.decision.reason)
    executed = mark_card_executed(pre.execution)
    if executed.decision.status is not DecisionStatus.LEGAL:
        return stop(executed.decision.status, executed.decision.reason)

    moved = resolve_basic_card_play(
        game_state,
        card_kind=card_kind,
        card_kind_checked=True,
        player_id=execution.player_id,
        card_instance_id=execution.card_instance_id,
        source_zone_id=execution.source_zone_id,
        battle_zone_id=battle_zone_id,
        graveyard_zone_id=graveyard_zone_id,
        summon_completed=summon_completed,
        spell_text_processed_in_order=spell_text_processed_in_order,
        replacement_effects_checked=replacement_effects_checked,
        movement_authorization_checked=movement_authorization_checked,
        movement_authorized=movement_authorized,
        creature_enters_tapped=creature_enters_tapped,
    )
    if moved.decision.status is not DecisionStatus.LEGAL or moved.result is None:
        return stop(moved.decision.status, moved.decision.reason)
    return MainStepResolutionResult(
        RuleDecision(DecisionStatus.LEGAL, "支払い済みカードの実行後処理と移動が完了しました。個別カード効果の自動解釈は対象外です", source),
        moved.result.game_state,
        executed.execution,
    )

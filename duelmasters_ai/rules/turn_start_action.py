"""Integrate verified turn-start untap choices with immutable GameState."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from duelmasters_ai.game.state import GameState
    from duelmasters_ai.game.turn import TurnCursor

from .status import DecisionStatus, RuleDecision
from .turn_start import UntapCardFacts, evaluate_turn_start_untap


@dataclass(frozen=True)
class TurnStartUntapActionResult:
    decision: RuleDecision
    game_state: GameState
    untapped_card_ids: tuple[str, ...] = ()
    silent_skill_pending_card_ids: tuple[str, ...] = ()


def execute_turn_start_untap(
    game_state: GameState,
    turn: TurnCursor,
    *,
    turn_player_id: str,
    cards: tuple[UntapCardFacts, ...],
    selected_untap_card_ids: tuple[str, ...],
    silent_skill_declined_card_ids: tuple[str, ...] = (),
    complete_snapshot_and_effect_checks_verified: bool,
) -> TurnStartUntapActionResult:
    """Apply the simultaneous untap selection only on the turn-start step.

    Card IDs in UntapCardFacts must be physical CardInstance.instance_id values.
    All prevention/continuous-effect facts and the completeness of the snapshot
    are caller-verified; absent confirmation this action does not mutate state.
    """
    from dataclasses import replace
    from duelmasters_ai.game.turn import TurnStep

    source = "総合ゲームルール Ver.1.55 105.1-105.6, 501.1-501.1a"

    def stop(status: DecisionStatus, reason: str) -> TurnStartUntapActionResult:
        return TurnStartUntapActionResult(RuleDecision(status, reason, source), game_state)

    if game_state.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "ゲーム状態の構造検査に失敗しています")
    if turn.step is not TurnStep.TURN_START:
        return stop(DecisionStatus.ILLEGAL, "ターン開始ステップ以外ではアンタップを実行できません")
    if turn.active_player_id != game_state.active_player_id or turn_player_id != turn.active_player_id:
        return stop(DecisionStatus.UNKNOWN, "ターンカーソル・ゲーム状態・ターンプレイヤーが一致しません")
    if not complete_snapshot_and_effect_checks_verified:
        return stop(DecisionStatus.UNKNOWN, "アンタップ対象の完全な盤面情報または継続・禁止効果が未確認です")

    current_instances = {
        card.instance_id: card
        for zone in game_state.zones
        for card in zone.cards
    }
    for fact in cards:
        instance = current_instances.get(fact.card_id)
        if instance is None:
            return stop(DecisionStatus.UNKNOWN, "盤面情報にあるカードがゲーム状態に存在しません")
        if instance.owner_id != fact.controller_id or instance.tapped != fact.tapped:
            return stop(DecisionStatus.UNKNOWN, "カード所有者またはタップ状態が盤面情報と一致しません")

    evaluated = evaluate_turn_start_untap(
        turn_player_id=turn_player_id,
        cards=cards,
        selected_untap_card_ids=selected_untap_card_ids,
        silent_skill_declined_card_ids=silent_skill_declined_card_ids,
    )
    if evaluated.decision.status is not DecisionStatus.LEGAL:
        return TurnStartUntapActionResult(evaluated.decision, game_state)

    card_locations = {
        card.instance_id: (zone_index, card_index, card)
        for zone_index, zone in enumerate(game_state.zones)
        for card_index, card in enumerate(zone.cards)
    }
    supplied = {fact.card_id: fact for fact in cards}
    if len(supplied) != len(cards):
        return stop(DecisionStatus.UNKNOWN, "アンタップ情報に重複カードがあります")
    if set(supplied) != set(card_locations):
        # This operation requires a complete snapshot of all owned battle/mana cards,
        # but other players' and unrelated zones are not included in the supplied facts.
        owned_relevant = {
            card.instance_id
            for zone in game_state.zones
            if zone.owner_id == turn_player_id
            for card in zone.cards
            if supplied.get(card.instance_id) is not None
        }
        if not set(supplied) <= set(card_locations) or owned_relevant != set(supplied):
            return stop(DecisionStatus.UNKNOWN, "盤面カード情報とゲーム状態のカードIDが一致しません")

    for card_id, fact in supplied.items():
        location = card_locations.get(card_id)
        if location is None:
            return stop(DecisionStatus.UNKNOWN, "盤面情報にあるカードがゲーム状態に存在しません")
        _, _, instance = location
        if instance.owner_id != turn_player_id or instance.tapped != fact.tapped:
            return stop(DecisionStatus.UNKNOWN, "カード所有者またはタップ状態が盤面情報と一致しません")

    selected = set(evaluated.untap_card_ids)
    new_zones = []
    for zone in game_state.zones:
        new_cards = tuple(
            replace(card, tapped=False) if card.instance_id in selected else card
            for card in zone.cards
        )
        new_zones.append(replace(zone, cards=new_cards))
    updated = replace(game_state, zones=tuple(new_zones), revision=game_state.revision + 1)
    if updated.validate_structure():
        return stop(DecisionStatus.UNKNOWN, "アンタップ後のゲーム状態が不整合です")
    return TurnStartUntapActionResult(
        RuleDecision(DecisionStatus.LEGAL, "選択されたカードを同時にアンタップしました", source),
        updated,
        evaluated.untap_card_ids,
        evaluated.silent_skill_trigger_card_ids,
    )

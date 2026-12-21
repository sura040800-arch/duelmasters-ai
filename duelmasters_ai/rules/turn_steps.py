"""Fail-closed baseline checks for draw and mana-charge steps.

Official Comprehensive Rules Ver.1.55: 500.6, 502.1, 503.1-503.2.
These functions validate only the baseline procedure after continuous,
replacement, and card-specific effects have been checked by a future rules layer.
They do not draw, move, or mutate cards.
"""
from dataclasses import dataclass

from duelmasters_ai.rules import DecisionStatus, RuleDecision


@dataclass(frozen=True)
class DrawStepFacts:
    is_first_player: bool
    is_first_turn: bool
    replacement_and_prevention_checked: bool
    deck_has_card: bool


@dataclass(frozen=True)
class ManaChargeFacts:
    replacement_and_continuous_effects_checked: bool
    allowed_charges_this_step: int
    charges_already_made: int
    hand_has_card: bool


def evaluate_draw_step(facts: DrawStepFacts) -> RuleDecision:
    source = "総合ゲームルール Ver.1.55 500.6, 502.1"
    if not isinstance(facts, DrawStepFacts) or any(
        not isinstance(value, bool)
        for value in (
            facts.is_first_player,
            facts.is_first_turn,
            facts.replacement_and_prevention_checked,
            facts.deck_has_card,
        )
    ):
        return RuleDecision(DecisionStatus.UNKNOWN, "ドローステップの確認情報が不正です", source)
    if not facts.replacement_and_prevention_checked:
        return RuleDecision(
            DecisionStatus.UNKNOWN,
            "ドローに関係する置換・禁止効果が確認されていません",
            source,
        )
    if facts.is_first_player and facts.is_first_turn:
        return RuleDecision(
            DecisionStatus.LEGAL,
            "先攻プレイヤーの第1ターンはドローステップを飛ばす",
            source,
        )
    if not facts.deck_has_card:
        return RuleDecision(
            DecisionStatus.UNKNOWN,
            "山札が空の状態でのドロー処理は敗北条件等を含む別ルール処理が必要",
            source,
        )
    return RuleDecision(
        DecisionStatus.LEGAL,
        "通常のドロー1枚を実行候補として確認",
        source,
    )


def evaluate_mana_charge(facts: ManaChargeFacts, *, choose_to_charge: bool) -> RuleDecision:
    source = "総合ゲームルール Ver.1.55 503.1-503.2"
    if (
        not isinstance(facts, ManaChargeFacts)
        or not isinstance(choose_to_charge, bool)
        or not isinstance(facts.replacement_and_continuous_effects_checked, bool)
        or isinstance(facts.allowed_charges_this_step, bool)
        or not isinstance(facts.allowed_charges_this_step, int)
        or isinstance(facts.charges_already_made, bool)
        or not isinstance(facts.charges_already_made, int)
        or not isinstance(facts.hand_has_card, bool)
    ):
        return RuleDecision(DecisionStatus.UNKNOWN, "マナチャージの確認情報が不正です", source)
    if not facts.replacement_and_continuous_effects_checked:
        return RuleDecision(
            DecisionStatus.UNKNOWN,
            "マナチャージ数に影響する継続・置換効果が確認されていません",
            source,
        )
    if facts.allowed_charges_this_step < 0 or facts.charges_already_made < 0:
        return RuleDecision(DecisionStatus.UNKNOWN, "マナチャージ回数の情報が不正です", "総合ゲームルール Ver.1.55 503.2")
    if facts.charges_already_made >= facts.allowed_charges_this_step and choose_to_charge:
        return RuleDecision(DecisionStatus.ILLEGAL, "このステップで可能なマナチャージ回数を超えています", "総合ゲームルール Ver.1.55 503.2")
    if not choose_to_charge:
        return RuleDecision(DecisionStatus.LEGAL, "マナチャージを行わない選択", "総合ゲームルール Ver.1.55 503.1")
    if not facts.hand_has_card:
        return RuleDecision(DecisionStatus.ILLEGAL, "手札にチャージするカードがありません", "総合ゲームルール Ver.1.55 503.1")
    return RuleDecision(DecisionStatus.LEGAL, "マナチャージ1回の実行候補を確認", source)

"""Fail-closed turn-start untap decision model.

Official Comprehensive Rules Ver.1.55: 105.1-105.6 and 501.1-501.1a.
This module validates a proposed simultaneous untap selection. It does not
mutate game state or resolve Silent Skill effects.
"""
from dataclasses import dataclass

from duelmasters_ai.rules import DecisionStatus, RuleDecision


@dataclass(frozen=True)
class UntapCardFacts:
    card_id: str
    controller_id: str
    zone: str
    tapped: bool
    is_field: bool = False
    field_is_inverted: bool = False
    untap_prevented: bool = False
    has_silent_skill: bool = False


@dataclass(frozen=True)
class TurnStartUntapResult:
    decision: RuleDecision
    untap_card_ids: tuple[str, ...] = ()
    silent_skill_trigger_card_ids: tuple[str, ...] = ()


def evaluate_turn_start_untap(
    *,
    turn_player_id: str,
    cards: tuple[UntapCardFacts, ...],
    selected_untap_card_ids: tuple[str, ...],
    silent_skill_declined_card_ids: tuple[str, ...] = (),
) -> TurnStartUntapResult:
    """Validate the turn player's simultaneous untap choices.

    The caller must supply a complete, current snapshot of that player's cards
    in relevant zones and verified prevention/continuous-effect facts.
    """
    if not turn_player_id.strip():
        return TurnStartUntapResult(RuleDecision(
            DecisionStatus.UNKNOWN, "ターンプレイヤーを確認できません",
            "総合ゲームルール Ver.1.55 501.1",
        ))
    ids = [card.card_id for card in cards]
    if any(not item.strip() for item in ids) or len(ids) != len(set(ids)):
        return TurnStartUntapResult(RuleDecision(
            DecisionStatus.UNKNOWN, "カード識別情報が不正または重複しています",
            "総合ゲームルール Ver.1.55 501.1",
        ))
    if any(card.controller_id != turn_player_id for card in cards):
        return TurnStartUntapResult(RuleDecision(
            DecisionStatus.UNKNOWN, "ターンプレイヤーのカードだけが入力されていることを確認できません",
            "総合ゲームルール Ver.1.55 501.1",
        ))
    if any(card.zone not in {"battle", "mana"} for card in cards):
        return TurnStartUntapResult(RuleDecision(
            DecisionStatus.UNKNOWN, "アンタップ対象ゾーンの判定が未対応です",
            "総合ゲームルール Ver.1.55 105.4a, 501.1",
        ))

    selected = set(selected_untap_card_ids)
    declined = set(silent_skill_declined_card_ids)
    if len(selected) != len(selected_untap_card_ids) or len(declined) != len(silent_skill_declined_card_ids):
        return TurnStartUntapResult(RuleDecision(
            DecisionStatus.UNKNOWN, "選択カードIDが重複しています",
            "総合ゲームルール Ver.1.55 501.1",
        ))
    known = set(ids)
    if not selected <= known or not declined <= known:
        return TurnStartUntapResult(RuleDecision(
            DecisionStatus.UNKNOWN, "選択されたカードが現在の盤面に存在しません",
            "総合ゲームルール Ver.1.55 501.1",
        ))

    eligible = {
        card.card_id for card in cards
        if card.tapped and not card.untap_prevented
        and not (card.is_field and card.field_is_inverted)
    }
    silent_declines = {
        card.card_id for card in cards
        if card.has_silent_skill and card.tapped and not card.untap_prevented
        and not (card.is_field and card.field_is_inverted)
    }
    if not selected <= eligible or not declined <= silent_declines:
        return TurnStartUntapResult(RuleDecision(
            DecisionStatus.ILLEGAL, "アンタップできないカード、またはサイレントスキルでないカードが選択されています",
            "総合ゲームルール Ver.1.55 105.4a, 105.5, 501.1-501.1a",
        ))
    if selected & declined:
        return TurnStartUntapResult(RuleDecision(
            DecisionStatus.ILLEGAL, "同じカードをアンタップとサイレントスキル不アンタップの両方に選べません",
            "総合ゲームルール Ver.1.55 501.1a",
        ))

    # A tapped Silent Skill creature that is not untapped is treated as having
    # its untap replaced; its effect becomes pending immediately, after which
    # other cards are untapped. Actual effect resolution is outside this model.
    silent_triggers = tuple(sorted(silent_declines - selected))
    return TurnStartUntapResult(
        RuleDecision(
            DecisionStatus.LEGAL,
            "選択されたカードの同時アンタップとサイレントスキル待機を確認",
            "総合ゲームルール Ver.1.55 501.1-501.1a",
        ),
        tuple(sorted(selected)),
        silent_triggers,
    )

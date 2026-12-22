"""Fail-closed preselection gate for two-race W-Mekreid summons.

Grounded narrowly in official Q&A 49940 and 49941. The caller supplies
verified card characteristics and legality facts. This module does not parse
card text, calculate costs, discover races, or perform actual summons.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision

SOURCE = "公式Q&A 49940・49941"


class MekreidSelectionPhase(str, Enum):
    READY_TO_SUMMON = "ready_to_summon"
    SUMMONING = "summoning"
    COMPLETE = "complete"


@dataclass(frozen=True)
class MekreidCandidate:
    """Verified snapshot of one revealed card at the preselection moment."""

    card_instance_id: str
    races: tuple[str, ...] | None
    cost: int | None
    is_creature: bool | None
    is_evolution: bool | None
    summon_otherwise_legal: bool | None
    evolution_source_available: bool | None
    facts_verified: bool


@dataclass(frozen=True)
class MekreidSelection:
    """Frozen full selection; selected cards are summoned one at a time."""

    allowed_races: tuple[str, str]
    maximum_cost: int
    selected_cards: tuple[MekreidCandidate, ...]
    summoned_card_ids: tuple[str, ...] = ()
    phase: MekreidSelectionPhase = MekreidSelectionPhase.READY_TO_SUMMON

    def confirm_next_summon(
        self, card_instance_id: str, *, summon_verified: bool
    ) -> tuple["MekreidSelection", RuleDecision]:
        if self.phase is MekreidSelectionPhase.COMPLETE:
            return self, _illegal("選択したカードの召喚処理はすべて完了しています")
        if type(summon_verified) is not bool:
            return self, _unknown("召喚結果の確認値が不正です")
        if not summon_verified:
            return self, _unknown("実際の召喚結果を確認できていません")
        next_index = len(self.summoned_card_ids)
        if next_index >= len(self.selected_cards):
            return self, _illegal("次に召喚する選択済みカードがありません")
        expected_id = self.selected_cards[next_index].card_instance_id
        if card_instance_id != expected_id:
            return self, _illegal("選択した順序と異なるカードを召喚しようとしています")
        updated_ids = self.summoned_card_ids + (card_instance_id,)
        phase = (
            MekreidSelectionPhase.COMPLETE
            if len(updated_ids) == len(self.selected_cards)
            else MekreidSelectionPhase.SUMMONING
        )
        return (
            MekreidSelection(
                self.allowed_races, self.maximum_cost, self.selected_cards,
                updated_ids, phase,
            ),
            _legal("事前選択済みカードの召喚完了を確認しました"),
        )


def begin_two_race_w_mekreid_selection(
    *,
    allowed_races: tuple[str, str],
    maximum_cost: int,
    selected_cards: tuple[MekreidCandidate, ...],
) -> tuple[MekreidSelection | None, RuleDecision]:
    """Validate and freeze every target before any selected creature is summoned.

    A card matching either specified race is eligible; it need not have both.
    For an evolution creature, an eligible evolution source must already be
    present at this preselection moment. A creature summoned earlier from this
    same effect cannot retroactively make a later selection legal.
    """
    if (
        not isinstance(allowed_races, tuple)
        or len(allowed_races) != 2
        or any(not isinstance(r, str) or not r.strip() for r in allowed_races)
        or allowed_races[0] == allowed_races[1]
    ):
        return None, _unknown("指定種族2つを正しく確認できません")
    if type(maximum_cost) is not int or maximum_cost < 0:
        return None, _unknown("指定コスト上限を確認できません")
    if not isinstance(selected_cards, tuple) or len(selected_cards) > 2:
        return None, _unknown("W・メクレイドの選択枚数が不正です")

    ids = []
    for card in selected_cards:
        if not isinstance(card, MekreidCandidate):
            return None, _unknown("選択カードの情報形式が不正です")
        if not isinstance(card.card_instance_id, str) or not card.card_instance_id.strip():
            return None, _unknown("カード個体を特定できません")
        ids.append(card.card_instance_id)
    if len(ids) != len(set(ids)):
        return None, _unknown("同じカード個体が重複して選択されています")

    allowed = set(allowed_races)
    for card in selected_cards:
        if type(card.facts_verified) is not bool or not card.facts_verified:
            return None, _unknown("選択カードの特性・召喚可否が未確認です")
        if (
            not isinstance(card.races, tuple)
            or any(not isinstance(r, str) or not r.strip() for r in card.races)
            or type(card.cost) is not int
            or type(card.is_creature) is not bool
            or type(card.is_evolution) is not bool
            or type(card.summon_otherwise_legal) is not bool
        ):
            return None, _unknown("選択カードの必要な特性情報が不足または不正です")
        if not card.is_creature:
            return None, _illegal("このメクレイド処理で選択するクリーチャーではありません")
        if not allowed.intersection(card.races):
            return None, _illegal("指定された2種族のどちらも持っていません")
        if card.cost > maximum_cost:
            return None, _illegal("指定されたコスト上限を超えています")
        if not card.summon_otherwise_legal:
            return None, _illegal("選択時点で召喚できないクリーチャーです")
        if card.is_evolution:
            if type(card.evolution_source_available) is not bool:
                return None, _unknown("進化元の有無を選択時点で確認できません")
            if not card.evolution_source_available:
                return None, _illegal("選択時点で進化元が存在しないため指定できません")

    phase = MekreidSelectionPhase.COMPLETE if not selected_cards else MekreidSelectionPhase.READY_TO_SUMMON
    return (
        MekreidSelection(allowed_races, maximum_cost, selected_cards, (), phase),
        _legal("全対象の事前指定を確認しました。以後は選択済みカードを1体ずつ召喚します"),
    )


def _legal(reason: str) -> RuleDecision:
    return RuleDecision(DecisionStatus.LEGAL, reason, SOURCE)


def _illegal(reason: str) -> RuleDecision:
    return RuleDecision(DecisionStatus.ILLEGAL, reason, SOURCE)


def _unknown(reason: str) -> RuleDecision:
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)

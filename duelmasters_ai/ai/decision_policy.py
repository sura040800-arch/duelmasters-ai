"""Fail-closed AI action selection over rule-verified proposals.

This module does not generate moves or determine legality. A rules module must
supply a RuleDecision for every proposal. Strategy scores only rank proposals
whose status is already LEGAL; they can never upgrade UNKNOWN or ILLEGAL.
"""
from dataclasses import dataclass
from math import isfinite

from duelmasters_ai.rules.status import DecisionStatus, RuleDecision

SOURCE = "AI decision policy: rule-verified candidate selection"


@dataclass(frozen=True)
class ActionCandidate:
    candidate_id: str
    rule_decision: RuleDecision
    strategy_score: float = 0.0


@dataclass(frozen=True)
class ActionSelection:
    decision: RuleDecision
    candidate_id: str | None = None
    strategy_score: float | None = None


def select_legal_action(candidates: tuple[ActionCandidate, ...]) -> ActionSelection:
    """Choose the highest-scored LEGAL candidate, preserving input order on ties.

    Empty, duplicate, or malformed candidate sets fail closed. If no legal
    candidate exists, UNKNOWN takes precedence over ILLEGAL because an
    unresolved option means the action space is not fully known.
    """
    if not candidates:
        return ActionSelection(
            RuleDecision(DecisionStatus.UNKNOWN, "選択可能な行動候補がありません", SOURCE)
        )

    if any(not isinstance(item, ActionCandidate) for item in candidates):
        return ActionSelection(
            RuleDecision(DecisionStatus.UNKNOWN, "行動候補の形式が不正です", SOURCE)
        )

    ids = [item.candidate_id for item in candidates]
    if any(not isinstance(value, str) or not value.strip() for value in ids):
        return ActionSelection(
            RuleDecision(DecisionStatus.UNKNOWN, "行動候補IDが空または不正です", SOURCE)
        )
    if len(ids) != len(set(ids)):
        return ActionSelection(
            RuleDecision(DecisionStatus.UNKNOWN, "行動候補IDが重複しています", SOURCE)
        )
    if any(not isinstance(item.rule_decision, RuleDecision)
           or not isinstance(item.rule_decision.status, DecisionStatus)
           for item in candidates):
        return ActionSelection(
            RuleDecision(DecisionStatus.UNKNOWN, "ルール判定結果がありません", SOURCE)
        )
    if any(isinstance(item.strategy_score, bool)
           or not isinstance(item.strategy_score, (int, float))
           or not isfinite(item.strategy_score) for item in candidates):
        return ActionSelection(
            RuleDecision(DecisionStatus.UNKNOWN, "戦略評価値が有限の数値ではありません", SOURCE)
        )

    legal = [
        (index, item) for index, item in enumerate(candidates)
        if item.rule_decision.status is DecisionStatus.LEGAL
    ]
    if not legal:
        status = (
            DecisionStatus.UNKNOWN
            if any(item.rule_decision.status is DecisionStatus.UNKNOWN
                   for item in candidates)
            else DecisionStatus.ILLEGAL
        )
        return ActionSelection(
            RuleDecision(status, "実行可能な合法行動を確認できません", SOURCE)
        )

    # Stable tie-break: keep the first proposal supplied by the rule/action layer.
    _, selected = max(legal, key=lambda pair: (pair[1].strategy_score, -pair[0]))
    return ActionSelection(
        RuleDecision(
            DecisionStatus.LEGAL,
            "ルール判定済みの合法行動から戦略評価値に基づき選択しました",
            selected.rule_decision.rule_reference or SOURCE,
        ),
        selected.candidate_id,
        float(selected.strategy_score),
    )

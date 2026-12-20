"""Fail-closed AI action selection over rule-verified proposals.

This module does not generate moves or determine legality. A rules module must
supply a RuleDecision for every proposal. Strategy scores only rank proposals
whose status is already LEGAL; they can never upgrade UNKNOWN or ILLEGAL.
Every proposal must be tied to the exact game-state revision being evaluated.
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
    state_revision: int | None = None


@dataclass(frozen=True)
class ActionSelection:
    decision: RuleDecision
    candidate_id: str | None = None
    strategy_score: float | None = None


def _unknown(reason: str) -> ActionSelection:
    return ActionSelection(RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE))


def select_legal_action(
    candidates: tuple[ActionCandidate, ...] | list[ActionCandidate],
    *,
    current_state_revision: int,
) -> ActionSelection:
    """Choose a legal proposal only if it was verified against the current state.

    Stale, missing, or malformed revisions fail closed. Ties preserve input
    order. If no legal candidate exists, UNKNOWN takes precedence over ILLEGAL.
    """
    if (isinstance(current_state_revision, bool)
            or not isinstance(current_state_revision, int)
            or current_state_revision < 0):
        return _unknown("現在のゲーム状態revisionが不正です")
    if not isinstance(candidates, (tuple, list)):
        return _unknown("行動候補一覧の形式が不正です")
    if not candidates:
        return _unknown("選択可能な行動候補がありません")
    if any(not isinstance(item, ActionCandidate) for item in candidates):
        return _unknown("行動候補の形式が不正です")

    ids = [item.candidate_id for item in candidates]
    if any(not isinstance(value, str) or not value.strip() for value in ids):
        return _unknown("行動候補IDが空または不正です")
    if len(ids) != len(set(ids)):
        return _unknown("行動候補IDが重複しています")
    if any(
        isinstance(item.state_revision, bool)
        or not isinstance(item.state_revision, int)
        or item.state_revision != current_state_revision
        for item in candidates
    ):
        return _unknown("行動候補が現在のゲーム状態revisionに基づいていません")
    if any(not isinstance(item.rule_decision, RuleDecision)
           or not isinstance(item.rule_decision.status, DecisionStatus)
           for item in candidates):
        return _unknown("ルール判定結果がありません")

    scores: list[float] = []
    for item in candidates:
        if isinstance(item.strategy_score, bool) or not isinstance(item.strategy_score, (int, float)):
            return _unknown("戦略評価値が有限の数値ではありません")
        try:
            score = float(item.strategy_score)
        except (OverflowError, TypeError, ValueError):
            return _unknown("戦略評価値が有限の数値ではありません")
        if not isfinite(score):
            return _unknown("戦略評価値が有限の数値ではありません")
        scores.append(score)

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
    selected_index, selected = max(
        legal, key=lambda pair: (scores[pair[0]], -pair[0])
    )
    return ActionSelection(
        RuleDecision(
            DecisionStatus.LEGAL,
            "ルール判定済みの合法行動から戦略評価値に基づき選択しました",
            selected.rule_decision.rule_reference or SOURCE,
        ),
        selected.candidate_id,
        scores[selected_index],
    )


def select_legal_action_for_state(game_state, candidates):
    """Select only proposals verified against the supplied current GameState.

    The revision is read from the state object itself, preventing callers from
    accidentally comparing candidates against an unrelated revision number.
    """
    from duelmasters_ai.game.state import GameState

    if not isinstance(game_state, GameState):
        return _unknown("ゲーム状態の形式が不正です")
    if game_state.validate_structure():
        return _unknown("ゲーム状態の構造検査に失敗しています")
    if (isinstance(game_state.revision, bool)
            or not isinstance(game_state.revision, int)
            or game_state.revision < 0):
        return _unknown("ゲーム状態revisionが不正です")
    return select_legal_action(
        candidates, current_state_revision=game_state.revision
    )

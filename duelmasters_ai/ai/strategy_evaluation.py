"""Deterministic strategy scoring over externally verified feature snapshots.

This module deliberately does not inspect card text, game rules, hidden zones,
or mutate GameState. A trusted rules/simulation adapter must supply a complete
feature snapshot for each rule-verified legal candidate. UNKNOWN/ILLEGAL
candidates are never scored into executable actions.
"""
from dataclasses import dataclass
from math import isfinite

from duelmasters_ai.rules.status import DecisionStatus

from .decision_policy import (
    ActionCandidate,
    ActionSelection,
    _unknown,
    select_legal_action,
)


@dataclass(frozen=True)
class StrategyFeatureSnapshot:
    """Numeric strategic observations for one candidate at one state revision."""

    state_revision: int
    values: tuple[tuple[str, float], ...]


@dataclass(frozen=True)
class LinearStrategyEvaluator:
    """Small deterministic weighted evaluator; weights are policy-versioned data."""

    weights: tuple[tuple[str, float], ...]
    policy_version: str

    def validate(self) -> str | None:
        if not isinstance(self.policy_version, str) or not self.policy_version.strip():
            return "戦略ポリシーのバージョンが不正です"
        if not isinstance(self.weights, tuple) or not self.weights:
            return "戦略評価の重みが空または不正です"
        names: list[str] = []
        for item in self.weights:
            if not isinstance(item, tuple) or len(item) != 2:
                return "戦略評価の重み形式が不正です"
            name, weight = item
            if not isinstance(name, str) or not name.strip():
                return "戦略特徴量名が空または不正です"
            if isinstance(weight, bool) or not isinstance(weight, (int, float)):
                return "戦略評価の重みが数値ではありません"
            try:
                numeric_weight = float(weight)
            except (OverflowError, TypeError, ValueError):
                return "戦略評価の重みが有限値ではありません"
            if not isfinite(numeric_weight):
                return "戦略評価の重みが有限値ではありません"
            names.append(name)
        if len(names) != len(set(names)):
            return "戦略特徴量名が重複しています"
        return None

    def score(self, snapshot: StrategyFeatureSnapshot, *, current_state_revision: int) -> float | None:
        """Return a score only for a complete, finite, state-matched feature vector."""
        error = self.validate()
        if error:
            return None
        if not isinstance(snapshot, StrategyFeatureSnapshot):
            return None
        if (isinstance(current_state_revision, bool)
                or not isinstance(current_state_revision, int)
                or current_state_revision < 0
                or isinstance(snapshot.state_revision, bool)
                or not isinstance(snapshot.state_revision, int)
                or snapshot.state_revision != current_state_revision):
            return None
        if not isinstance(snapshot.values, tuple):
            return None

        values: dict[str, float] = {}
        for item in snapshot.values:
            if not isinstance(item, tuple) or len(item) != 2:
                return None
            name, value = item
            if not isinstance(name, str) or not name.strip() or name in values:
                return None
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return None
            try:
                numeric_value = float(value)
            except (OverflowError, TypeError, ValueError):
                return None
            if not isfinite(numeric_value):
                return None
            values[name] = numeric_value

        weights = dict(self.weights)
        if set(values) != set(weights):
            return None
        total = 0.0
        for name, weight in weights.items():
            total += float(weight) * values[name]
            if not isfinite(total):
                return None
        return total


def select_with_strategy(
    candidates: tuple[ActionCandidate, ...] | list[ActionCandidate],
    feature_snapshots: tuple[tuple[str, StrategyFeatureSnapshot], ...],
    evaluator: LinearStrategyEvaluator,
    *,
    current_state_revision: int,
) -> ActionSelection:
    """Score verified legal candidates and select the highest-scoring legal one.

    Every LEGAL candidate must have exactly one complete feature snapshot for
    the current state revision. Non-legal candidates are never scored or
    promoted. Missing/stale/malformed features return UNKNOWN, not a fallback.
    """
    if not isinstance(candidates, (tuple, list)) or not candidates:
        return _unknown("行動候補一覧が空または不正です")
    if not isinstance(feature_snapshots, tuple):
        return _unknown("戦略特徴量スナップショット一覧が不正です")
    if not isinstance(evaluator, LinearStrategyEvaluator) or evaluator.validate():
        return _unknown("戦略評価器が不正です")
    if (isinstance(current_state_revision, bool)
            or not isinstance(current_state_revision, int)
            or current_state_revision < 0):
        return _unknown("現在のゲーム状態revisionが不正です")

    snapshot_map: dict[str, StrategyFeatureSnapshot] = {}
    for item in feature_snapshots:
        if not isinstance(item, tuple) or len(item) != 2:
            return _unknown("戦略特徴量スナップショットの形式が不正です")
        candidate_id, snapshot = item
        if not isinstance(candidate_id, str) or not candidate_id.strip():
            return _unknown("戦略特徴量の候補IDが不正です")
        if candidate_id in snapshot_map:
            return _unknown("戦略特徴量の候補IDが重複しています")
        if not isinstance(snapshot, StrategyFeatureSnapshot):
            return _unknown("戦略特徴量スナップショットが不正です")
        snapshot_map[candidate_id] = snapshot

    scored: list[ActionCandidate] = []
    seen_ids: set[str] = set()
    for candidate in candidates:
        if not isinstance(candidate, ActionCandidate):
            return _unknown("行動候補の形式が不正です")
        if (not isinstance(candidate.candidate_id, str)
                or not candidate.candidate_id.strip()
                or candidate.candidate_id in seen_ids):
            return _unknown("行動候補IDが空・不正または重複しています")
        seen_ids.add(candidate.candidate_id)
        if (isinstance(candidate.state_revision, bool)
                or not isinstance(candidate.state_revision, int)
                or candidate.state_revision != current_state_revision):
            return _unknown("行動候補が現在のゲーム状態revisionに基づいていません")
        if not hasattr(candidate.rule_decision, "status") or not isinstance(
            candidate.rule_decision.status, DecisionStatus
        ):
            return _unknown("行動候補に有効なルール判定結果がありません")
        if candidate.rule_decision.status is DecisionStatus.LEGAL:
            snapshot = snapshot_map.get(candidate.candidate_id)
            if snapshot is None:
                return _unknown("合法候補に対応する戦略特徴量がありません")
            score = evaluator.score(
                snapshot, current_state_revision=current_state_revision
            )
            if score is None:
                return _unknown("戦略特徴量が不完全・不正・古いため評価できません")
            scored.append(ActionCandidate(
                candidate.candidate_id,
                candidate.rule_decision,
                score,
                candidate.state_revision,
            ))
        else:
            # A strategy score cannot turn UNKNOWN or ILLEGAL into LEGAL.
            scored.append(candidate)

    if set(snapshot_map) != {
        item.candidate_id for item in candidates
        if item.rule_decision.status is DecisionStatus.LEGAL
    }:
        return _unknown("合法候補以外の特徴量、または未対応の候補IDがあります")

    return select_legal_action(
        scored, current_state_revision=current_state_revision
    )

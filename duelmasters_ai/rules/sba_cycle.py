"""Fail-closed coordinator for repeated state-based-action checks.

This is orchestration only: rule-specific detectors and atomic batch appliers
must be supplied by verified rule modules. It does not claim full SBA coverage.
Official basis: Comprehensive Rules Ver.1.55, 703.1-703.3.
"""
from dataclasses import dataclass
from typing import Callable

from duelmasters_ai.game.state import GameState
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 703.1-703.3"


@dataclass(frozen=True)
class SBAEvaluation:
    decision: RuleDecision
    applicable_action_ids: tuple[str, ...]
    detection_complete: bool
    continuous_effects_applied: bool


@dataclass(frozen=True)
class SBABatchApplication:
    decision: RuleDecision
    game_state: GameState
    event_id: str


@dataclass(frozen=True)
class SBACycleResult:
    decision: RuleDecision
    game_state: GameState
    passes: int
    batches_applied: int
    stable: bool


def run_sba_check_cycle(
    game_state: GameState,
    *,
    evaluate: Callable[[GameState], SBAEvaluation],
    apply_batch: Callable[[GameState, tuple[str, ...]], SBABatchApplication],
    max_passes: int = 32,
) -> SBACycleResult:
    """Repeat complete checks; each non-empty pass is one atomic SBA event.

    The evaluator must include all registered SBA classes and apply continuous
    effects before determining applicability. Missing coverage is UNKNOWN.
    Triggered abilities are intentionally outside this cycle.
    """
    def stop(status: DecisionStatus, reason: str, passes: int, batches: int):
        return SBACycleResult(RuleDecision(status, reason, SOURCE),
                              current, passes, batches, False)

    current = game_state
    if max_passes < 1:
        return stop(DecisionStatus.UNKNOWN, "再チェック上限が不正です", 0, 0)
    batches = 0
    seen_states = {repr(current)}
    for pass_number in range(1, max_passes + 1):
        try:
            evaluation = evaluate(current)
        except Exception:
            return stop(DecisionStatus.UNKNOWN, "状況起因処理の完全な検査に失敗しました", pass_number, batches)
        if not isinstance(evaluation, SBAEvaluation):
            return stop(DecisionStatus.UNKNOWN, "検査結果の形式を確認できません", pass_number, batches)
        if (evaluation.decision.status is not DecisionStatus.LEGAL
                or not evaluation.detection_complete
                or not evaluation.continuous_effects_applied):
            return stop(DecisionStatus.UNKNOWN,
                        "全状況起因処理の検出、または常在型能力・継続的効果の反映を確認できません",
                        pass_number, batches)
        action_ids = evaluation.applicable_action_ids
        if len(set(action_ids)) != len(action_ids) or any(not x.strip() for x in action_ids):
            return stop(DecisionStatus.UNKNOWN, "同時処理対象の識別情報が不正です", pass_number, batches)
        if not action_ids:
            return SBACycleResult(
                RuleDecision(DecisionStatus.LEGAL,
                             "完全な検査で該当する状況起因処理がなく、状態が安定しています",
                             SOURCE), current, pass_number, batches, True)
        if pass_number == max_passes:
            return stop(DecisionStatus.UNKNOWN, "再チェック上限に達したため安定を確認できません", pass_number, batches)
        try:
            applied = apply_batch(current, action_ids)
        except Exception:
            return stop(DecisionStatus.UNKNOWN, "状況起因処理の同時バッチ適用に失敗しました", pass_number, batches)
        if (not isinstance(applied, SBABatchApplication)
                or applied.decision.status is not DecisionStatus.LEGAL
                or not applied.event_id.strip()
                or applied.game_state == current
                or applied.game_state.revision <= current.revision
                or applied.game_state.validate_structure()):
            return stop(DecisionStatus.UNKNOWN,
                        "同時イベントの合法な適用または状態の前進を確認できません",
                        pass_number, batches)
        fingerprint = repr(applied.game_state)
        if fingerprint in seen_states:
            return stop(DecisionStatus.UNKNOWN, "状態が循環したため安全に停止しました",
                        pass_number, batches)
        seen_states.add(fingerprint)
        current = applied.game_state
        batches += 1
    return stop(DecisionStatus.UNKNOWN, "状況起因処理の安定を確認できません", max_passes, batches)

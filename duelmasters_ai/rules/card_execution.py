"""Fail-closed card execution lifecycle (official rule 601.1).

Caller-supplied booleans and cost values are compatibility inputs only. Until
an audited evaluator issues shared, state-bound evidence, this module cannot
advance an execution to a LEGAL payment or execution stage.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 601.1a-601.1g"


class ExecutionStage(str, Enum):
    DECLARED = "declared"
    HELD = "held"
    CIVILIZATIONS_PAID = "civilizations_paid"
    COST_DETERMINED = "cost_determined"
    MANA_PAID = "mana_paid"
    PRE_EXECUTION_DONE = "pre_execution_done"
    EXECUTED = "executed"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class CardExecution:
    player_id: str
    card_instance_id: str
    source_zone_id: str
    stage: ExecutionStage
    selected_cost_effect_ids: tuple[str, ...] = ()
    effective_cost: int | None = None
    from_mana_zone: bool = False


@dataclass(frozen=True)
class ExecutionResult:
    decision: RuleDecision
    execution: CardExecution | None


def _result(status, reason, execution):
    return ExecutionResult(RuleDecision(status, reason, SOURCE), execution)


def _valid_execution(execution: CardExecution) -> bool:
    return (
        isinstance(execution, CardExecution)
        and isinstance(execution.stage, ExecutionStage)
        and all(
            isinstance(value, str) and value.strip()
            for value in (
                execution.player_id,
                execution.card_instance_id,
                execution.source_zone_id,
            )
        )
        and isinstance(execution.selected_cost_effect_ids, tuple)
        and all(
            isinstance(value, str) and value.strip()
            for value in execution.selected_cost_effect_ids
        )
        and len(execution.selected_cost_effect_ids)
        == len(set(execution.selected_cost_effect_ids))
        and (
            execution.effective_cost is None
            or (
                type(execution.effective_cost) is int
                and execution.effective_cost >= 0
            )
        )
        and type(execution.from_mana_zone) is bool
    )


def _invalid_execution():
    return _result(
        DecisionStatus.UNKNOWN,
        "カード実行記録の型または内容を検証できません",
        None,
    )


def _unverified(execution, reason):
    return _result(DecisionStatus.UNKNOWN, reason, execution)


def declare_card_execution(
    *,
    player_id: str,
    card_instance_id: str,
    source_zone_id: str,
    prohibited: bool,
    alternative_cost_payable: bool,
    cost_effects_checked: bool,
    selected_cost_effect_ids: tuple[str, ...] = (),
    from_mana_zone: bool = False,
) -> ExecutionResult:
    """Check declaration shape; caller claims cannot establish legality (601.1a-b)."""
    if (
        type(prohibited) is not bool
        or type(alternative_cost_payable) is not bool
        or type(cost_effects_checked) is not bool
        or type(from_mana_zone) is not bool
    ):
        return _unverified(None, "実行可否の確認値が不正です")
    if not isinstance(selected_cost_effect_ids, tuple) or any(
        not isinstance(value, str) or not value.strip()
        for value in selected_cost_effect_ids
    ):
        return _unverified(None, "コスト効果IDを検証できません")
    if not all(
        isinstance(value, str) and value.strip()
        for value in (player_id, card_instance_id, source_zone_id)
    ):
        return _unverified(None, "プレイヤー・カード・元ゾーンを特定できません")
    if len(selected_cost_effect_ids) != len(set(selected_cost_effect_ids)):
        return _unverified(None, "コスト効果の選択が重複しています")
    if prohibited:
        return _result(DecisionStatus.ILLEGAL, "カードの実行が禁止されています", None)
    if not cost_effects_checked:
        return _unverified(None, "適用するコスト変更効果を確認できません")
    if not alternative_cost_payable:
        return _result(DecisionStatus.ILLEGAL, "代替コストを支払えないという判定です", None)
    return _unverified(
        None,
        "呼び出し側の確認値だけでは公式の実行宣言を認定できません",
    )


def mark_civilizations_paid(
    execution: CardExecution, *, payment_verified: bool
) -> ExecutionResult:
    if not _valid_execution(execution):
        return _invalid_execution()
    if execution.stage != ExecutionStage.HELD:
        return _result(DecisionStatus.ILLEGAL, "文明支払いの順序が不正です", execution)
    if type(payment_verified) is not bool:
        return _unverified(execution, "文明支払いの確認値が不正です")
    return _unverified(
        execution,
        "呼び出し側のBooleanでは文明支払いを証明できません",
    )


def determine_execution_cost(
    execution: CardExecution,
    *,
    effective_cost: int | None,
    modifiers_checked: bool,
) -> ExecutionResult:
    if not _valid_execution(execution):
        return _invalid_execution()
    if execution.stage != ExecutionStage.CIVILIZATIONS_PAID:
        return _result(DecisionStatus.ILLEGAL, "文明支払い後にコストを決定してください", execution)
    if (
        type(modifiers_checked) is not bool
        or type(effective_cost) is not int
        or effective_cost < 0
    ):
        return _unverified(execution, "コスト変更効果または実効コストを検証できません")
    return _unverified(
        execution,
        "呼び出し側のコスト値とBooleanでは実効コストを証明できません",
    )


def mark_execution_mana_paid(
    execution: CardExecution,
    *,
    payment_verified: bool,
    paid_card_ids: tuple[str, ...] = (),
) -> ExecutionResult:
    if not _valid_execution(execution):
        return _invalid_execution()
    if execution.stage != ExecutionStage.COST_DETERMINED:
        return _result(DecisionStatus.ILLEGAL, "コスト確定前にマナ支払いはできません", execution)
    if type(payment_verified) is not bool:
        return _unverified(execution, "マナ支払いの確認値が不正です")
    if not isinstance(paid_card_ids, tuple) or any(
        not isinstance(value, str) or not value.strip()
        for value in paid_card_ids
    ):
        return _unverified(execution, "支払いカードIDを検証できません")
    if len(paid_card_ids) != len(set(paid_card_ids)):
        return _unverified(execution, "支払いカードIDが重複しています")
    if execution.from_mana_zone and execution.card_instance_id not in paid_card_ids:
        return _result(
            DecisionStatus.ILLEGAL,
            "マナゾーンから実行するカード自身を支払い対象に含める必要があります",
            execution,
        )
    return _unverified(
        execution,
        "呼び出し側のBooleanとカードID一覧ではマナ支払いを証明できません",
    )


def mark_pre_execution_done(
    execution: CardExecution,
    *,
    required_actions_checked: bool,
    required_actions_done: bool,
) -> ExecutionResult:
    if not _valid_execution(execution):
        return _invalid_execution()
    if execution.stage != ExecutionStage.MANA_PAID:
        return _result(DecisionStatus.ILLEGAL, "マナ支払い後の処理順序が不正です", execution)
    if (
        type(required_actions_checked) is not bool
        or type(required_actions_done) is not bool
    ):
        return _unverified(execution, "実行前処理の確認値が不正です")
    if not required_actions_checked:
        return _unverified(execution, "実行前に必要な処理を確認できません")
    if not required_actions_done:
        return _result(
            DecisionStatus.ILLEGAL,
            "実行前に必要な処理が完了していないという判定です",
            execution,
        )
    return _unverified(
        execution,
        "呼び出し側のBooleanでは実行前処理の完了を証明できません",
    )


def mark_card_executed(execution: CardExecution) -> ExecutionResult:
    if not _valid_execution(execution):
        return _invalid_execution()
    if execution.stage != ExecutionStage.PRE_EXECUTION_DONE:
        return _result(
            DecisionStatus.ILLEGAL,
            "コスト支払いと実行前処理の完了前には実行できません",
            execution,
        )
    return _unverified(
        execution,
        "共有発行器の一回限りのカード実行証拠がありません",
    )

"""Explicit, fail-closed card execution lifecycle (official rule 601.1)."""
from dataclasses import dataclass, replace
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
        and all(isinstance(value, str) and value.strip() for value in (
            execution.player_id, execution.card_instance_id, execution.source_zone_id,
        ))
        and isinstance(execution.selected_cost_effect_ids, tuple)
        and all(isinstance(value, str) and value.strip()
                for value in execution.selected_cost_effect_ids)
        and len(execution.selected_cost_effect_ids)
            == len(set(execution.selected_cost_effect_ids))
        and (execution.effective_cost is None or (
            isinstance(execution.effective_cost, int)
            and not isinstance(execution.effective_cost, bool)
            and execution.effective_cost >= 0
        ))
        and type(execution.from_mana_zone) is bool
    )


def _invalid_execution():
    return _result(
        DecisionStatus.UNKNOWN,
        "カード実行記録の型または内容を検証できません",
        None,
    )


def declare_card_execution(*, player_id: str, card_instance_id: str,
                           source_zone_id: str, prohibited: bool,
                           alternative_cost_payable: bool,
                           cost_effects_checked: bool,
                           selected_cost_effect_ids: tuple[str, ...] = (),
                           from_mana_zone: bool = False) -> ExecutionResult:
    """Declare execution and lock the applicable cost-effect choices (601.1a-b)."""
    if type(cost_effects_checked) is not bool or type(prohibited) is not bool or type(alternative_cost_payable) is not bool or type(from_mana_zone) is not bool:
        return _result(DecisionStatus.UNKNOWN, "実行可否の確認値が不正です", None)
    if not isinstance(selected_cost_effect_ids, tuple) or any(
        not isinstance(value, str) or not value.strip()
        for value in selected_cost_effect_ids
    ):
        return _result(DecisionStatus.UNKNOWN, "コスト効果IDを検証できません", None)
    if not isinstance(player_id, str) or not isinstance(card_instance_id, str) or not isinstance(source_zone_id, str):
        return _result(DecisionStatus.UNKNOWN, "プレイヤー・カード・元ゾーンの識別子が不正です", None)
    if not cost_effects_checked:
        return _result(DecisionStatus.UNKNOWN, "適用するコスト変更効果を確認できません", None)
    if not all(x.strip() for x in (player_id, card_instance_id, source_zone_id)):
        return _result(DecisionStatus.UNKNOWN, "プレイヤー・カード・元ゾーンを特定できません", None)
    if len(selected_cost_effect_ids) != len(set(selected_cost_effect_ids)):
        return _result(DecisionStatus.UNKNOWN, "コスト効果の選択が重複しています", None)
    if prohibited:
        return _result(DecisionStatus.ILLEGAL, "カードの実行が禁止されています", None)
    if not alternative_cost_payable:
        return _result(DecisionStatus.ILLEGAL, "宣言時点で代替コストを支払えません", None)
    execution = CardExecution(player_id, card_instance_id, source_zone_id,
                              ExecutionStage.HELD, selected_cost_effect_ids,
                              None, from_mana_zone)
    return _result(DecisionStatus.LEGAL, "実行を宣言し、カードを保留状態にしました", execution)


def mark_civilizations_paid(execution: CardExecution, *, payment_verified: bool) -> ExecutionResult:
    if not _valid_execution(execution):
        return _invalid_execution()
    if type(payment_verified) is not bool:
        return _result(DecisionStatus.UNKNOWN, "文明支払いの確認値が不正です", None)
    if execution.stage != ExecutionStage.HELD:
        return _result(DecisionStatus.ILLEGAL, "文明支払いの順序が不正です", execution)
    if not payment_verified:
        return _result(DecisionStatus.UNKNOWN, "文明支払いの検証が未完了です", execution)
    return _result(DecisionStatus.LEGAL, "文明の支払いを確認しました", replace(execution, stage=ExecutionStage.CIVILIZATIONS_PAID))


def determine_execution_cost(execution: CardExecution, *, effective_cost: int | None,
                             modifiers_checked: bool) -> ExecutionResult:
    if not _valid_execution(execution):
        return _invalid_execution()
    if type(modifiers_checked) is not bool:
        return _result(DecisionStatus.UNKNOWN, "コスト変更効果の確認値が不正です", execution)
    if execution.stage != ExecutionStage.CIVILIZATIONS_PAID:
        return _result(DecisionStatus.ILLEGAL, "文明支払い後にコストを決定してください", execution)
    if (type(effective_cost) is not int or effective_cost < 0
            or not modifiers_checked):
        return _result(DecisionStatus.UNKNOWN, "コスト変更効果または実際の整数コストが未確定です", execution)
    return _result(DecisionStatus.LEGAL, "適用後のマナコストを確定しました",
                   replace(execution, stage=ExecutionStage.COST_DETERMINED, effective_cost=effective_cost))


def mark_execution_mana_paid(execution: CardExecution, *, payment_verified: bool,
                             paid_card_ids: tuple[str, ...] = ()) -> ExecutionResult:
    if not _valid_execution(execution):
        return _invalid_execution()
    if type(payment_verified) is not bool:
        return _result(DecisionStatus.UNKNOWN, "マナ支払いの確認値が不正です", execution)
    if not isinstance(paid_card_ids, tuple) or any(
        not isinstance(value, str) or not value.strip() for value in paid_card_ids
    ):
        return _result(DecisionStatus.UNKNOWN, "支払いカードIDを検証できません", execution)
    if execution.stage != ExecutionStage.COST_DETERMINED:
        return _result(DecisionStatus.ILLEGAL, "コスト確定前にマナ支払いはできません", execution)
    if not payment_verified:
        return _result(DecisionStatus.UNKNOWN, "マナ支払いの検証が未完了です", execution)
    if execution.from_mana_zone and execution.card_instance_id not in paid_card_ids:
        return _result(DecisionStatus.ILLEGAL, "マナゾーンから実行するカード自身をタップして支払う必要があります", execution)
    if len(paid_card_ids) != len(set(paid_card_ids)):
        return _result(DecisionStatus.UNKNOWN, "支払いに使用したカードIDが重複しています", execution)
    return _result(DecisionStatus.LEGAL, "マナ支払いを確認しました",
                   replace(execution, stage=ExecutionStage.MANA_PAID))


def mark_pre_execution_done(execution: CardExecution, *, required_actions_checked: bool,
                            required_actions_done: bool) -> ExecutionResult:
    if not _valid_execution(execution):
        return _invalid_execution()
    if type(required_actions_checked) is not bool or type(required_actions_done) is not bool:
        return _result(DecisionStatus.UNKNOWN, "実行前処理の確認値が不正です", execution)
    if execution.stage != ExecutionStage.MANA_PAID:
        return _result(DecisionStatus.ILLEGAL, "マナ支払い後の処理順序が不正です", execution)
    if not required_actions_checked:
        return _result(DecisionStatus.UNKNOWN, "実行前に必要な処理を確認できません", execution)
    if not required_actions_done:
        return _result(DecisionStatus.ILLEGAL, "実行前に必要な処理が完了していません", execution)
    return _result(DecisionStatus.LEGAL, "実行前処理を確認しました",
                   replace(execution, stage=ExecutionStage.PRE_EXECUTION_DONE))


def mark_card_executed(execution: CardExecution) -> ExecutionResult:
    if not _valid_execution(execution):
        return _invalid_execution()
    if execution.stage != ExecutionStage.PRE_EXECUTION_DONE:
        return _result(DecisionStatus.ILLEGAL, "コスト支払いと実行前処理の完了前には実行できません", execution)
    return _result(DecisionStatus.LEGAL, "カードを即座に実行する段階に進みました",
                   replace(execution, stage=ExecutionStage.EXECUTED))

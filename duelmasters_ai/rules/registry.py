"""Versioned rule-check registry with a fail-closed default.

A checker may be registered only with an explicit official rule reference.
This registry is infrastructure, not a source of Duel Masters rules by itself.
"""
from dataclasses import dataclass
from typing import Callable

from .status import DecisionStatus, RuleDecision, unsupported


@dataclass(frozen=True)
class ActionProposal:
    action_type: str
    actor_id: str
    parameters: tuple[tuple[str, str], ...] = ()


RuleChecker = Callable[[object, ActionProposal], RuleDecision]


@dataclass(frozen=True)
class VerifiedRuleChecker:
    checker: RuleChecker
    official_reference: str


class RuleRegistry:
    def __init__(self) -> None:
        self._checkers: dict[str, VerifiedRuleChecker] = {}

    def register(
        self,
        action_type: str,
        checker: RuleChecker,
        official_reference: str,
    ) -> None:
        if not isinstance(action_type, str) or not action_type.strip():
            raise ValueError("action_type は空または不正です")
        if not callable(checker):
            raise ValueError("checker は呼び出し可能である必要があります")
        if not isinstance(official_reference, str) or not official_reference.strip():
            raise ValueError("公式ルールの根拠が必要です")
        if action_type in self._checkers:
            raise ValueError(f"checker は登録済みです: {action_type}")
        self._checkers[action_type] = VerifiedRuleChecker(
            checker=checker,
            official_reference=official_reference,
        )

    def evaluate(self, state: object, proposal: ActionProposal) -> RuleDecision:
        if (
            not isinstance(proposal, ActionProposal)
            or not isinstance(proposal.action_type, str)
            or not proposal.action_type.strip()
            or not isinstance(proposal.actor_id, str)
            or not proposal.actor_id.strip()
            or not isinstance(proposal.parameters, tuple)
            or any(
                not isinstance(pair, tuple)
                or len(pair) != 2
                or not all(isinstance(value, str) for value in pair)
                for pair in proposal.parameters
            )
        ):
            return unsupported("行動提案の形式が不正です", "公式ルール確認・実装待ち")

        verified = self._checkers.get(proposal.action_type)
        if verified is None:
            return unsupported(
                f"未登録の行動: {proposal.action_type}",
                "公式ルール確認・実装待ち",
            )

        try:
            decision = verified.checker(state, proposal)
        except Exception:
            return unsupported(
                f"ルールcheckerの評価中に例外が発生: {proposal.action_type}",
                verified.official_reference,
            )
        if (
            not isinstance(decision, RuleDecision)
            or not isinstance(decision.status, DecisionStatus)
            or not isinstance(decision.reason, str)
            or not decision.reason.strip()
        ):
            return unsupported(
                f"checker の戻り値が不正: {proposal.action_type}",
                verified.official_reference,
            )

        # Never allow a checker to claim legality without carrying its registered
        # official rule reference into the decision.
        if decision.status is DecisionStatus.LEGAL:
            return RuleDecision(
                status=DecisionStatus.LEGAL,
                reason=decision.reason,
                rule_reference=verified.official_reference,
            )
        return RuleDecision(
            status=decision.status,
            reason=decision.reason,
            rule_reference=decision.rule_reference or verified.official_reference,
        )

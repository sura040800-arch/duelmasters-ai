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
        if not action_type.strip():
            raise ValueError("action_type は空にできません")
        if not official_reference.strip():
            raise ValueError("公式ルールの根拠が必要です")
        if action_type in self._checkers:
            raise ValueError(f"checker は登録済みです: {action_type}")
        self._checkers[action_type] = VerifiedRuleChecker(
            checker=checker,
            official_reference=official_reference,
        )

    def evaluate(self, state: object, proposal: ActionProposal) -> RuleDecision:
        verified = self._checkers.get(proposal.action_type)
        if verified is None:
            return unsupported(
                f"未登録の行動: {proposal.action_type}",
                "公式ルール確認・実装待ち",
            )

        decision = verified.checker(state, proposal)
        if not isinstance(decision, RuleDecision):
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

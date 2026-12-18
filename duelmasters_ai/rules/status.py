"""Fail-closed rule decision types."""

from dataclasses import dataclass
from enum import Enum


class DecisionStatus(str, Enum):
    LEGAL = "legal"
    ILLEGAL = "illegal"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class RuleDecision:
    status: DecisionStatus
    reason: str
    rule_reference: str | None = None

    @property
    def may_execute(self) -> bool:
        """Only an explicitly verified legal decision may execute."""
        return self.status is DecisionStatus.LEGAL


def unsupported(feature: str, rule_reference: str | None = None) -> RuleDecision:
    return RuleDecision(
        status=DecisionStatus.UNKNOWN,
        reason=f"未対応または未確認のため実行不可: {feature}",
        rule_reference=rule_reference,
    )

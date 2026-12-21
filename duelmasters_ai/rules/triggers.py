"""Explicit pending-trigger handling; this is infrastructure, not a card-effect engine.

Official rule references: Comprehensive Rules Ver.1.55, 500.4 and 501.2-501.2a.
A trigger becomes pending only after its rule-specific eligibility is verified.\nFor turn-start abilities, candidates must pass the 501.2a zone-entry gate before\nbeing added to this queue. The turn player must declare
which pending ability to resolve; this module never invents an ordering or
resolves an effect by itself.
"""
from dataclasses import dataclass
from enum import Enum

from duelmasters_ai.rules import DecisionStatus, RuleDecision


class TriggerStatus(str, Enum):
    PENDING = "pending"
    DECLARED = "declared"
    RESOLVED = "resolved"


@dataclass(frozen=True)
class PendingTrigger:
    trigger_id: str
    controller_id: str
    source_card_id: str
    rule_reference: str
    status: TriggerStatus = TriggerStatus.PENDING

    def __post_init__(self) -> None:
        for field_name in ("trigger_id", "controller_id", "source_card_id", "rule_reference"):
            if not getattr(self, field_name).strip():
                raise ValueError(f"{field_name} は空にできません")


@dataclass(frozen=True)
class TriggerQueue:
    """Immutable queue of triggers awaiting explicit declaration/resolution."""

    triggers: tuple[PendingTrigger, ...] = ()

    def add(self, trigger: PendingTrigger) -> "TriggerQueue":
        if any(item.trigger_id == trigger.trigger_id for item in self.triggers):
            raise ValueError("trigger_id は重複できません")
        return TriggerQueue(self.triggers + (trigger,))

    def declare(self, trigger_id: str, *, declaring_player_id: str) -> tuple["TriggerQueue", RuleDecision]:
        trigger = next((item for item in self.triggers if item.trigger_id == trigger_id), None)
        if trigger is None or trigger.status is not TriggerStatus.PENDING:
            return self, RuleDecision(DecisionStatus.UNKNOWN, "宣言可能な待機中能力を確認できません", "総合ゲームルール Ver.1.55 501.2")
        if trigger.controller_id != declaring_player_id:
            return self, RuleDecision(DecisionStatus.ILLEGAL, "能力のコントローラー以外による宣言", "総合ゲームルール Ver.1.55 501.2")
        updated = tuple(
            PendingTrigger(x.trigger_id, x.controller_id, x.source_card_id, x.rule_reference, TriggerStatus.DECLARED)
            if x.trigger_id == trigger_id else x
            for x in self.triggers
        )
        return TriggerQueue(updated), RuleDecision(DecisionStatus.LEGAL, "待機中能力の解決宣言を記録", "総合ゲームルール Ver.1.55 501.2")

    def mark_resolved(self, trigger_id: str) -> tuple["TriggerQueue", RuleDecision]:
        trigger = next((item for item in self.triggers if item.trigger_id == trigger_id), None)
        if trigger is None or trigger.status is not TriggerStatus.DECLARED:
            return self, RuleDecision(DecisionStatus.UNKNOWN, "宣言済み能力であることを確認できません", "総合ゲームルール Ver.1.55 501.2")
        updated = tuple(
            PendingTrigger(x.trigger_id, x.controller_id, x.source_card_id, x.rule_reference, TriggerStatus.RESOLVED)
            if x.trigger_id == trigger_id else x
            for x in self.triggers
        )
        return TriggerQueue(updated), RuleDecision(DecisionStatus.LEGAL, "効果解決完了を記録", "総合ゲームルール Ver.1.55 501.2")

    @property
    def has_pending_or_declared(self) -> bool:
        return any(x.status is not TriggerStatus.RESOLVED for x in self.triggers)

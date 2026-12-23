"""Explicit pending-trigger handling; this is infrastructure, not a card-effect engine.

Official rule references: Comprehensive Rules Ver.1.55, 500.4, 501.2-501.2a, and 603.3.
A trigger becomes pending only after its rule-specific eligibility is verified.
For turn-start abilities, candidates must pass the 501.2a zone-entry gate before
being added to this queue. The turn player must declare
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
class IconAbilitySnapshot:
    """Immutable icon ability content captured when its parent trigger fires.

    This is a caller-verified snapshot, not a parser or effect interpreter.
    """
    icon_id: str
    source_card_id: str
    printed_text: str

    def __post_init__(self) -> None:
        for field_name in ("icon_id", "source_card_id", "printed_text"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} は空にできません")


@dataclass(frozen=True)
class PendingTrigger:
    trigger_id: str
    controller_id: str
    source_card_id: str
    rule_reference: str
    status: TriggerStatus = TriggerStatus.PENDING
    icon_ability_snapshots: tuple[IconAbilitySnapshot, ...] = ()

    def __post_init__(self) -> None:
        for field_name in ("trigger_id", "controller_id", "source_card_id", "rule_reference"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} は空でない文字列である必要があります")
        if not isinstance(self.status, TriggerStatus):
            raise ValueError("status は TriggerStatus である必要があります")
        if not isinstance(self.icon_ability_snapshots, tuple) or any(
            not isinstance(item, IconAbilitySnapshot)
            for item in self.icon_ability_snapshots
        ):
            raise ValueError("icon_ability_snapshots は IconAbilitySnapshot の tuple である必要があります")
        icon_keys = tuple(
            (item.source_card_id, item.icon_id)
            for item in self.icon_ability_snapshots
        )
        if len(icon_keys) != len(set(icon_keys)):
            raise ValueError("同一発生源カード内の icon_id は重複できません")

    def with_status(self, status: TriggerStatus) -> "PendingTrigger":
        """Change lifecycle status without dropping trigger-time evidence."""
        if not isinstance(status, TriggerStatus):
            raise ValueError("status は TriggerStatus である必要があります")
        return PendingTrigger(
            trigger_id=self.trigger_id,
            controller_id=self.controller_id,
            source_card_id=self.source_card_id,
            rule_reference=self.rule_reference,
            status=status,
            icon_ability_snapshots=self.icon_ability_snapshots,
        )


@dataclass(frozen=True)
class TriggerQueue:
    """Immutable queue of triggers awaiting explicit declaration/resolution."""

    triggers: tuple[PendingTrigger, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.triggers, tuple):
            raise ValueError("triggers は PendingTrigger の tuple である必要があります")
        if any(not isinstance(item, PendingTrigger) for item in self.triggers):
            raise ValueError("triggers には PendingTrigger のみ指定できます")
        trigger_ids = tuple(item.trigger_id for item in self.triggers)
        if len(trigger_ids) != len(set(trigger_ids)):
            raise ValueError("trigger_id は重複できません")

    def add(self, trigger: PendingTrigger) -> "TriggerQueue":
        if not isinstance(trigger, PendingTrigger):
            raise ValueError("追加する値は PendingTrigger である必要があります")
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
            x.with_status(TriggerStatus.DECLARED)
            if x.trigger_id == trigger_id else x
            for x in self.triggers
        )
        return TriggerQueue(updated), RuleDecision(DecisionStatus.LEGAL, "待機中能力の解決宣言を記録", "総合ゲームルール Ver.1.55 501.2")

    def declaration_candidates(
        self, *, turn_player_id: str, non_turn_player_id: str
    ) -> tuple[tuple[str, ...], RuleDecision]:
        """Return pending trigger IDs for the controller who acts next.

        Rule 603.3 processes pending triggered abilities in turn-player order.
        The controller chooses the order among their own simultaneous
        abilities; the engine does not choose a card effect or resolve it.
        """
        source = "総合ゲームルール Ver.1.55 603.3"
        if (
            not isinstance(turn_player_id, str) or not turn_player_id.strip()
            or not isinstance(non_turn_player_id, str) or not non_turn_player_id.strip()
            or turn_player_id == non_turn_player_id
        ):
            return (), RuleDecision(DecisionStatus.UNKNOWN, "両プレイヤーを特定できません", source)
        if any(
            item.controller_id not in (turn_player_id, non_turn_player_id)
            for item in self.triggers
        ):
            return (), RuleDecision(DecisionStatus.UNKNOWN, "誘発能力のコントローラーが対戦中の2人と一致しません", source)
        if any(item.status is TriggerStatus.DECLARED for item in self.triggers):
            return (), RuleDecision(DecisionStatus.UNKNOWN, "現在宣言済みの誘発能力の解決完了が先です", source)
        pending = tuple(item for item in self.triggers if item.status is TriggerStatus.PENDING)
        active = tuple(item.trigger_id for item in pending if item.controller_id == turn_player_id)
        if active:
            return active, RuleDecision(DecisionStatus.LEGAL, "ターン・プレイヤーの待機中誘発能力から選択します", source)
        non_active = tuple(item.trigger_id for item in pending if item.controller_id == non_turn_player_id)
        return non_active, RuleDecision(DecisionStatus.LEGAL, "非ターン・プレイヤーの待機中誘発能力から選択します", source)

    def declare_in_turn_player_order(
        self, trigger_id: str, *, declaring_player_id: str,
        turn_player_id: str, non_turn_player_id: str,
    ) -> tuple["TriggerQueue", RuleDecision]:
        candidates, decision = self.declaration_candidates(
            turn_player_id=turn_player_id, non_turn_player_id=non_turn_player_id
        )
        if decision.status is not DecisionStatus.LEGAL:
            return self, decision
        if declaring_player_id != (
            turn_player_id if any(
                item.controller_id == turn_player_id and item.trigger_id in candidates
                for item in self.triggers
            ) else non_turn_player_id
        ):
            return self, RuleDecision(
                DecisionStatus.ILLEGAL, "現在の優先順で宣言するプレイヤーではありません",
                "総合ゲームルール Ver.1.55 603.3",
            )
        if trigger_id not in candidates:
            return self, RuleDecision(
                DecisionStatus.ILLEGAL, "603.3の順序で現在宣言できない誘発能力です",
                "総合ゲームルール Ver.1.55 603.3",
            )
        return self.declare(trigger_id, declaring_player_id=declaring_player_id)

    def mark_resolved(self, trigger_id: str) -> tuple["TriggerQueue", RuleDecision]:
        trigger = next((item for item in self.triggers if item.trigger_id == trigger_id), None)
        if trigger is None or trigger.status is not TriggerStatus.DECLARED:
            return self, RuleDecision(DecisionStatus.UNKNOWN, "宣言済み能力であることを確認できません", "総合ゲームルール Ver.1.55 501.2")
        updated = tuple(
            x.with_status(TriggerStatus.RESOLVED)
            if x.trigger_id == trigger_id else x
            for x in self.triggers
        )
        return TriggerQueue(updated), RuleDecision(DecisionStatus.LEGAL, "効果解決完了を記録", "総合ゲームルール Ver.1.55 501.2")

    @property
    def has_pending_or_declared(self) -> bool:
        return any(x.status is not TriggerStatus.RESOLVED for x in self.triggers)

"""Simultaneous effect ordering for Comprehensive Game Rules Ver.1.54, 101.4.

This is a queue policy only. It does not discover, interpret, or execute effects.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.54 101.4-101.4g"


class EffectClass(str, Enum):
    S_TRIGGER = "s_trigger"
    S_BACK = "s_back"
    G_STRIKE = "g_strike"
    SABAKI_Z = "sabaki_z"
    OTHER = "other"


SPECIAL_CLASSES = {
    EffectClass.S_TRIGGER, EffectClass.S_BACK,
    EffectClass.G_STRIKE, EffectClass.SABAKI_Z,
}


class QueueStatus(str, Enum):
    READY = "ready"
    RESOLVING = "resolving"


@dataclass(frozen=True)
class PendingEffect:
    effect_id: str
    controller_id: str
    effect_class: EffectClass
    arrival_order: int


@dataclass(frozen=True)
class EffectQueue:
    turn_player_id: str
    non_turn_player_id: str
    pending: tuple[PendingEffect, ...] = ()
    resolving_effect_id: str | None = None
    next_arrival_order: int = 0

    def __post_init__(self):
        if not self.turn_player_id.strip() or not self.non_turn_player_id.strip():
            raise ValueError("プレイヤーIDは空にできません")
        if self.turn_player_id == self.non_turn_player_id:
            raise ValueError("ターンプレイヤーと非ターンプレイヤーは異なる必要があります")
        ids = [x.effect_id for x in self.pending]
        if len(ids) != len(set(ids)):
            raise ValueError("effect_id は重複できません")

    def add(self, effect_id: str, controller_id: str, effect_class: EffectClass):
        if not effect_id.strip():
            return RuleDecision(DecisionStatus.UNKNOWN, "効果IDを特定できません", SOURCE), self
        if controller_id not in (self.turn_player_id, self.non_turn_player_id):
            return RuleDecision(DecisionStatus.UNKNOWN, "効果のコントローラーを特定できません", SOURCE), self
        if not isinstance(effect_class, EffectClass):
            return RuleDecision(DecisionStatus.UNKNOWN, "効果分類を確認できません", SOURCE), self
        if effect_id == self.resolving_effect_id or any(x.effect_id == effect_id for x in self.pending):
            return RuleDecision(DecisionStatus.UNKNOWN, "効果IDが重複しています", SOURCE), self
        item = PendingEffect(effect_id, controller_id, effect_class, self.next_arrival_order)
        return (RuleDecision(DecisionStatus.LEGAL, "待機効果を登録しました", SOURCE),
                EffectQueue(self.turn_player_id, self.non_turn_player_id,
                            self.pending + (item,), self.resolving_effect_id,
                            self.next_arrival_order + 1))

    def next_effect(self):
        if self.resolving_effect_id is not None:
            return RuleDecision(DecisionStatus.UNKNOWN, "現在の効果の解決完了を先に記録してください", SOURCE), None, self
        if not self.pending:
            return RuleDecision(DecisionStatus.LEGAL, "待機効果はありません", SOURCE), None, self

        special = [x for x in self.pending if x.effect_class in SPECIAL_CLASSES]
        if special:
            # 101.4a: special shield abilities resolve turn player first.
            # 101.4g: newly waiting special abilities preempt older waiting ones.
            newest = max(x.arrival_order for x in special)
            newest_batch = [x for x in special if x.arrival_order == newest]
            active = [x for x in newest_batch if x.controller_id == self.turn_player_id]
            candidates = active or [x for x in newest_batch if x.controller_id == self.non_turn_player_id]
        else:
            active = [x for x in self.pending if x.controller_id == self.turn_player_id]
            candidates = active or [x for x in self.pending if x.controller_id == self.non_turn_player_id]

        # The controller chooses among their eligible effects; the engine
        # returns the candidate IDs and never invents the player's choice.
        ids = tuple(x.effect_id for x in candidates)
        return RuleDecision(DecisionStatus.LEGAL, "次に解決可能な効果候補を提示します", SOURCE), ids, self

    def declare(self, effect_id: str):
        decision, candidates, _ = self.next_effect()
        if decision.status is not DecisionStatus.LEGAL or candidates is None or effect_id not in candidates:
            return RuleDecision(DecisionStatus.ILLEGAL if candidates is not None else DecisionStatus.UNKNOWN,
                                "現在のルール順で宣言できない効果です", SOURCE), self
        return RuleDecision(DecisionStatus.LEGAL, "効果の解決を開始しました", SOURCE), EffectQueue(
            self.turn_player_id, self.non_turn_player_id, self.pending,
            effect_id, self.next_arrival_order)

    def finish(self, effect_id: str, *, resolution_confirmed: bool):
        if self.resolving_effect_id != effect_id:
            return RuleDecision(DecisionStatus.UNKNOWN, "解決中の効果IDと一致しません", SOURCE), self
        if not resolution_confirmed:
            return RuleDecision(DecisionStatus.UNKNOWN, "効果の解決完了が確認できません", SOURCE), self
        remaining = tuple(x for x in self.pending if x.effect_id != effect_id)
        return RuleDecision(DecisionStatus.LEGAL, "効果の解決完了を記録しました", SOURCE), EffectQueue(
            self.turn_player_id, self.non_turn_player_id, remaining,
            None, self.next_arrival_order)

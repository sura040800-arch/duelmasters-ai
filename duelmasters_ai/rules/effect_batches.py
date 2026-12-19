"""Batch-aware effect ordering helpers for Comprehensive Rules 101.4a-101.4g.

Callers must group effects that became pending at the same rules-defined timing.
This module does not detect triggers or execute card text.
"""
from dataclasses import dataclass
from .effect_ordering import EffectClass, SPECIAL_CLASSES
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.54 101.4-101.4g"

@dataclass(frozen=True)
class BatchedPendingEffect:
    effect_id: str
    controller_id: str
    effect_class: EffectClass
    batch_id: str
    arrival_order: int

@dataclass(frozen=True)
class EffectBatchQueue:
    turn_player_id: str
    non_turn_player_id: str
    pending: tuple[BatchedPendingEffect, ...] = ()
    resolving_effect_id: str | None = None
    resolving_effect_class: EffectClass | None = None
    priority_batch_id: str | None = None

    def add(self, effect_id: str, controller_id: str, effect_class: EffectClass, batch_id: str, *, triggered_during_special_resolution: bool = False):
        if self.resolving_effect_id is not None and not effect_id.strip():
            return _unknown("解決中に発生した効果を特定できません"), self
        if not effect_id.strip() or not batch_id.strip():
            return _unknown("効果IDまたは同時発生バッチIDがありません"), self
        if controller_id not in (self.turn_player_id, self.non_turn_player_id):
            return _unknown("効果コントローラーを確認できません"), self
        if any(x.effect_id == effect_id for x in self.pending) or effect_id == self.resolving_effect_id:
            return _unknown("効果IDが重複しています"), self
        if triggered_during_special_resolution and (self.resolving_effect_class not in SPECIAL_CLASSES or effect_class not in SPECIAL_CLASSES):
            return _unknown("101.4gはS・トリガー等の解決中に新たに待機したS・トリガー等に限られます"), self
        order = max((x.arrival_order for x in self.pending), default=-1) + 1
        item = BatchedPendingEffect(effect_id, controller_id, effect_class, batch_id, order)
        priority = batch_id if triggered_during_special_resolution else self.priority_batch_id
        return RuleDecision(DecisionStatus.LEGAL, "待機効果を同時発生バッチに登録しました", SOURCE), EffectBatchQueue(self.turn_player_id, self.non_turn_player_id, self.pending + (item,), self.resolving_effect_id, self.resolving_effect_class, priority)

    def choices(self):
        if self.resolving_effect_id is not None:
            return _unknown("現在の効果の解決完了が先です"), ()
        if not self.pending:
            return RuleDecision(DecisionStatus.LEGAL, "待機効果はありません", SOURCE), ()
        special = [x for x in self.pending if x.effect_class in SPECIAL_CLASSES]
        pool = special if special else list(self.pending)
        if special and self.priority_batch_id is not None:
            preferred = [x for x in special if x.batch_id == self.priority_batch_id]
            if preferred:
                pool = preferred
        active = [x for x in pool if x.controller_id == self.turn_player_id]
        eligible = active or [x for x in pool if x.controller_id == self.non_turn_player_id]
        return RuleDecision(DecisionStatus.LEGAL, "ルール順で選択可能な効果を提示しました", SOURCE), tuple(x.effect_id for x in eligible)

    def declare(self, effect_id: str):
        decision, choices = self.choices()
        if decision.status is not DecisionStatus.LEGAL or effect_id not in choices:
            return _unknown("現在選択できない効果です"), self
        return RuleDecision(DecisionStatus.LEGAL, "効果の解決を開始しました", SOURCE), EffectBatchQueue(self.turn_player_id, self.non_turn_player_id, self.pending, effect_id, next(x.effect_class for x in self.pending if x.effect_id == effect_id), self.priority_batch_id)

    def finish(self, effect_id: str, *, confirmed: bool):
        if self.resolving_effect_id != effect_id or not confirmed:
            return _unknown("解決中の効果または完了事実を確認できません"), self
        remaining = tuple(x for x in self.pending if x.effect_id != effect_id)
        return RuleDecision(DecisionStatus.LEGAL, "効果の解決完了を記録しました", SOURCE), EffectBatchQueue(self.turn_player_id, self.non_turn_player_id, remaining, None, None, self.priority_batch_id)

def _unknown(reason):
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)
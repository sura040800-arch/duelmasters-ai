"""Ordered instruction sequencing for one spell/ability resolution.

Official basis: Comprehensive Game Rules Ver.1.54, 302.2, 606.2,
and 110.3a-b. This records order only; it does not interpret card text.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.54: 110.3a-b / 302.2 / 606.2"


class EffectSequenceStatus(str, Enum):
    READY = "ready"
    RESOLVING = "resolving"
    COMPLETE = "complete"


@dataclass(frozen=True)
class EffectResolutionSequence:
    instruction_count: int
    next_instruction: int = 0
    status: EffectSequenceStatus = EffectSequenceStatus.READY
    deferred_trigger_ids: tuple[str, ...] = ()

    def __post_init__(self):
        if self.instruction_count < 1:
            raise ValueError("instruction_count は1以上である必要があります")
        if not 0 <= self.next_instruction <= self.instruction_count:
            raise ValueError("next_instruction が範囲外です")
        if len(set(self.deferred_trigger_ids)) != len(self.deferred_trigger_ids):
            raise ValueError("trigger_id は重複できません")
        if self.status is EffectSequenceStatus.COMPLETE and self.next_instruction != self.instruction_count:
            raise ValueError("未処理の指示がある状態を完了にはできません")

    @property
    def is_complete(self) -> bool:
        return self.status is EffectSequenceStatus.COMPLETE

    def defer_trigger(self, trigger_id: str) -> tuple[RuleDecision, "EffectResolutionSequence"]:
        if self.is_complete:
            return _unknown("効果解決完了後の誘発能力はこの処理列に追加できません"), self
        if not trigger_id.strip():
            return _unknown("誘発能力IDを特定できません"), self
        if trigger_id in self.deferred_trigger_ids:
            return _unknown("同じ誘発能力IDが既に登録されています"), self
        updated = EffectResolutionSequence(
            self.instruction_count, self.next_instruction,
            EffectSequenceStatus.RESOLVING,
            self.deferred_trigger_ids + (trigger_id,),
        )
        return RuleDecision(DecisionStatus.LEGAL,
                            "現在の効果解決後に処理する誘発能力として記録しました",
                            SOURCE), updated

    def complete_instruction(
        self,
        instruction_index: int,
        *,
        instruction_checked: bool,
        possible_parts_completed: bool,
    ) -> tuple[RuleDecision, "EffectResolutionSequence"]:
        if self.is_complete:
            return _unknown("既に効果解決が完了しています"), self
        if instruction_index != self.next_instruction:
            return _unknown("カード文章の順番と異なる指示を処理しようとしています"), self
        if not instruction_checked:
            return _unknown("この指示の内容を公式情報で確認できていません"), self
        if not possible_parts_completed:
            return _unknown("実行可能な部分の処理完了を確認できていません"), self

        next_index = self.next_instruction + 1
        status = (EffectSequenceStatus.COMPLETE
                  if next_index == self.instruction_count
                  else EffectSequenceStatus.RESOLVING)
        updated = EffectResolutionSequence(
            self.instruction_count, next_index, status,
            self.deferred_trigger_ids,
        )
        reason = ("全ての指示を順番に処理しました"
                  if status is EffectSequenceStatus.COMPLETE
                  else "次の指示へ進めます")
        return RuleDecision(DecisionStatus.LEGAL, reason, SOURCE), updated

    def take_deferred_triggers(self) -> tuple[RuleDecision, tuple[str, ...], "EffectResolutionSequence"]:
        if not self.is_complete:
            return (_unknown("現在の効果解決が終わるまで誘発能力を処理できません"),
                    (), self)
        ids = self.deferred_trigger_ids
        updated = EffectResolutionSequence(self.instruction_count,
                                           self.next_instruction,
                                           self.status, ())
        return RuleDecision(DecisionStatus.LEGAL,
                            "効果解決後に処理する誘発能力を引き渡しました",
                            SOURCE), ids, updated


def _unknown(reason: str) -> RuleDecision:
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)

"""Attack cancellation when a Tamaseed/Creature stops being a creature.

Grounded in official Q&A 49938 and Comprehensive Game Rules Ver.1.55,
attack processing rules. This is a fail-closed sequencing gate: the caller
must supply verified current characteristics and trigger-resolution facts.
It does not parse card text or discover characteristic-changing effects.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision

SOURCE = "公式Q&A 49938 / 総合ゲームルール Ver.1.55 506"


class AttackContinuationPhase(str, Enum):
    ATTACKING = "attacking"
    CANCELLED_WAITING_EFFECTS = "cancelled_waiting_effects"
    ATTACK_END = "attack_end"
    COMPLETE = "complete"


@dataclass(frozen=True)
class AttackContinuation:
    """Track whether an already-declared attack remains in progress.

    Once the attacker is confirmed to stop being a creature during the attack,
    cancellation is permanent for that attack—even if it later becomes a
    creature again. Waiting effects must resolve before the attack-end step.
    """

    attacker_id: str
    phase: AttackContinuationPhase = AttackContinuationPhase.ATTACKING

    def observe_attacker_creature_status(
        self, is_creature: bool, *, status_verified: bool
    ) -> tuple["AttackContinuation", RuleDecision]:
        if self.phase is not AttackContinuationPhase.ATTACKING:
            return self, _unknown("この攻撃は継続中ではありません。攻撃の再開はできません")
        if type(status_verified) is not bool or type(is_creature) is not bool:
            return self, _unknown("攻撃クリーチャーの特性確認値が不正です")
        if not status_verified:
            return self, _unknown("攻撃クリーチャーが現在クリーチャーか確認できていません")
        if not is_creature:
            return AttackContinuation(
                self.attacker_id, AttackContinuationPhase.CANCELLED_WAITING_EFFECTS
            ), _legal("攻撃中にクリーチャーでなくなったため攻撃を中止します")
        return self, _legal("攻撃クリーチャーはクリーチャーであり、攻撃を継続します")

    def resolve_cancelled_attack_effects(
        self, *, all_waiting_effects_resolved: bool
    ) -> tuple["AttackContinuation", RuleDecision]:
        if self.phase is not AttackContinuationPhase.CANCELLED_WAITING_EFFECTS:
            return self, _unknown("中止された攻撃の待機効果を解決する段階ではありません")
        if type(all_waiting_effects_resolved) is not bool:
            return self, _unknown("待機効果の解決確認値が不正です")
        if not all_waiting_effects_resolved:
            return self, _unknown("攻撃中止時点で待機している効果が残っています")
        return AttackContinuation(
            self.attacker_id, AttackContinuationPhase.ATTACK_END
        ), _legal("待機している効果をすべて解決し、攻撃終了ステップへ進みます")

    def complete_attack_end_step(
        self, *, attack_end_step_resolved: bool
    ) -> tuple["AttackContinuation", RuleDecision]:
        if self.phase is not AttackContinuationPhase.ATTACK_END:
            return self, _unknown("攻撃終了ステップへ進める状態ではありません")
        if type(attack_end_step_resolved) is not bool:
            return self, _unknown("攻撃終了ステップの確認値が不正です")
        if not attack_end_step_resolved:
            return self, _unknown("攻撃終了ステップの処理が完了していません")
        return AttackContinuation(
            self.attacker_id, AttackContinuationPhase.COMPLETE
        ), _legal("攻撃終了ステップが完了しました")


def _legal(reason: str) -> RuleDecision:
    return RuleDecision(DecisionStatus.LEGAL, reason, SOURCE)


def _unknown(reason: str) -> RuleDecision:
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)

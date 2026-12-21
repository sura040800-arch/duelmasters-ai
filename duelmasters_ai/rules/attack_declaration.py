"""Attack declaration sequencing from Comprehensive Game Rules Ver.1.55, 506.1-506.2.

All card-specific legality and attack restrictions are supplied as verified facts.
This module records one attack at a time; it does not mutate game state.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 506.1-506.2"


class AttackPhase(str, Enum):
    SELECT_ATTACKER = "select_attacker"
    DECLARE_TARGET = "declare_target"
    DECLARED = "declared"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class AttackDeclaration:
    phase: AttackPhase = AttackPhase.SELECT_ATTACKER
    attacker_id: str | None = None
    target_id: str | None = None
    target_is_player: bool | None = None
    forced_attackers_remaining: tuple[str, ...] = ()

    def select_attacker(self, attacker_id: str | None, *,
                        eligibility_verified: bool,
                        forced_attackers_remaining: tuple[str, ...] = ()):
        if self.phase is not AttackPhase.SELECT_ATTACKER:
            return self, _unknown("攻撃クリーチャー選択段階ではありません")
        if not eligibility_verified:
            return self, _unknown("攻撃可能条件・攻撃制限・強制攻撃を確認できていません")
        if len(set(forced_attackers_remaining)) != len(forced_attackers_remaining):
            return self, _unknown("強制攻撃対象が重複しています")
        if attacker_id is None:
            if forced_attackers_remaining:
                return self, _unknown("攻撃を強制されているクリーチャーが残っています")
            return AttackDeclaration(AttackPhase.SKIPPED), _legal(
                "攻撃クリーチャーを指定せず、残りのサブステップを飛ばします")
        if not attacker_id.strip():
            return self, _unknown("攻撃クリーチャーを特定できません")
        if attacker_id not in forced_attackers_remaining and not eligibility_verified:
            return self, _unknown("攻撃可能性を確認できていません")
        return AttackDeclaration(AttackPhase.DECLARE_TARGET, attacker_id,
                                 None, None, forced_attackers_remaining), _legal(
            "攻撃クリーチャーを選択しました。タップと攻撃先指定へ進みます")

    def declare_target(self, target_id: str, *, target_is_player: bool,
                       target_legality_verified: bool,
                       attacker_tapped: bool):
        if self.phase is not AttackPhase.DECLARE_TARGET:
            return self, _unknown("攻撃先を指定する段階ではありません")
        if not target_id.strip() or not target_legality_verified or not attacker_tapped:
            return self, _unknown("攻撃先の適正性または攻撃クリーチャーのタップを確認できていません")
        remaining = tuple(x for x in self.forced_attackers_remaining
                          if x != self.attacker_id)
        return AttackDeclaration(AttackPhase.DECLARED, self.attacker_id,
                                 target_id, target_is_player, remaining), _legal(
            "攻撃クリーチャーと攻撃先を記録しました")

    def next_attack(self, *, attack_triggers_resolved: bool):
        if self.phase is not AttackPhase.DECLARED:
            return self, _unknown("攻撃宣言が完了していません")
        if not attack_triggers_resolved:
            return self, _unknown("攻撃宣言による誘発能力が未解決です")
        return AttackDeclaration(AttackPhase.SELECT_ATTACKER,
                                 forced_attackers_remaining=self.forced_attackers_remaining), _legal(
            "次の攻撃宣言へ進みます")


def _legal(reason):
    return RuleDecision(DecisionStatus.LEGAL, reason, SOURCE)


def _unknown(reason):
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)

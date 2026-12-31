"""Blocker declaration sequencing from Comprehensive Game Rules Ver.1.55, 507.1-507.2c.

The caller supplies local sequencing acknowledgements and resolved redirection results.
These inputs are not trusted evidence and cannot authorize live GameState mutation.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 507.1-507.2c"


class BlockPhase(str, Enum):
    SELECT = "select"
    RESOLVE = "resolve"
    COMPLETE = "complete"


@dataclass(frozen=True)
class BlockFlow:
    attacker_id: str
    phase: BlockPhase = BlockPhase.SELECT
    selected_ids: tuple[str, ...] = ()
    forced_ids: tuple[str, ...] = ()
    resolved_ids: tuple[str, ...] = ()
    final_target_id: str | None = None
    final_target_is_blocker: bool = False
    blocked: bool = False

    def select_blockers(self, selected_ids: tuple[str, ...], *,
                        eligibility_verified: bool, forced_ids: tuple[str, ...]):
        if self.phase is not BlockPhase.SELECT:
            return self, _unknown("ブロッカー選択段階ではありません")
        if (
            not isinstance(self.attacker_id, str) or not self.attacker_id.strip()
            or type(eligibility_verified) is not bool
            or not isinstance(selected_ids, tuple)
            or not isinstance(forced_ids, tuple)
            or any(not isinstance(x, str) or not x.strip()
                   for x in selected_ids + forced_ids)
        ):
            return self, _unknown("攻撃者ID・選択ID・確認入力の型または値が不正です")
        if not eligibility_verified:
            return self, _unknown("選択可能な能力と条件を確認できていません")
        if len(set(selected_ids)) != len(selected_ids):
            return self, _unknown("選択したクリーチャーが重複しています")
        if len(set(forced_ids)) != len(forced_ids) or not set(forced_ids).issubset(selected_ids):
            return self, _unknown("強制ブロック対象をすべて選択していません")
        phase = BlockPhase.RESOLVE if selected_ids else BlockPhase.COMPLETE
        return BlockFlow(self.attacker_id, phase, tuple(selected_ids), tuple(forced_ids)), _legal(
            "選択した能力使用クリーチャーをローカルシーケンスに記録しました")

    def resolve_selected_ability(self, creature_id: str, *,
                                 resolution_confirmed: bool,
                                 target_changed_to: str | None,
                                 target_change_is_blocker: bool):
        if self.phase is not BlockPhase.RESOLVE:
            return self, _unknown("選択能力の解決段階ではありません")
        if (
            not isinstance(creature_id, str) or not creature_id.strip()
            or type(resolution_confirmed) is not bool
            or (target_changed_to is not None
                and (not isinstance(target_changed_to, str) or not target_changed_to.strip()))
            or type(target_change_is_blocker) is not bool
        ):
            return self, _unknown("能力ID・解決確認・変更先・ブロッカー判定の入力が不正です")
        if creature_id not in self.selected_ids or creature_id in self.resolved_ids:
            return self, _unknown("選択されていない、または解決済みの能力です")
        if not resolution_confirmed:
            return self, _unknown("能力の解決結果が確認できていません")
        if target_change_is_blocker and (
            target_changed_to is None or target_changed_to != creature_id
        ):
            return self, _unknown(
                "ブロッカー能力の最終攻撃先は、その能力を使用したクリーチャー自身である必要があります"
            )
        resolved = self.resolved_ids + (creature_id,)
        # The last resolving ability that changes the target determines its final state.
        final_target = self.final_target_id
        final_is_blocker = self.final_target_is_blocker
        if target_changed_to is not None:
            final_target = target_changed_to
            final_is_blocker = target_change_is_blocker and target_changed_to == creature_id
        complete = len(resolved) == len(self.selected_ids)
        blocked = final_is_blocker if complete else self.blocked
        return BlockFlow(self.attacker_id, BlockPhase.COMPLETE if complete else BlockPhase.RESOLVE,
                         self.selected_ids, self.forced_ids, resolved,
                         final_target, final_is_blocker, blocked), _legal(
            "選択能力の解決結果をローカルシーケンスに記録しました")

    def confirm_block_status(self, *, all_abilities_resolved: bool):
        if self.phase is not BlockPhase.COMPLETE:
            return self, _unknown("選択した能力がすべて解決していません")
        if type(all_abilities_resolved) is not bool:
            return self, _unknown("能力解決完了の確認入力が不正です")
        if not all_abilities_resolved:
            return self, _unknown("能力解決の完了を確認できていません")
        return self, _legal("攻撃がブロックされたかどうかをローカルシーケンス上で確認しました")


def _legal(reason):
    return RuleDecision(DecisionStatus.LEGAL, reason, SOURCE)


def _unknown(reason):
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)

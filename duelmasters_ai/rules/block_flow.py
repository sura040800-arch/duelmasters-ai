"""Blocker declaration sequencing from Comprehensive Game Rules Ver.1.55, 507.1-507.2c.

This is a non-authoritative sequencing adapter. Caller-supplied booleans and
redirection values are not trusted provenance and cannot authorize live-game
legality or prove that card abilities resolved. A LEGAL result here means only
that this local immutable flow accepted its inputs. Production integration must
also require the integration-owned, state/event-bound evidence issuer. This
module does not mutate GameState.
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
        if type(eligibility_verified) is not bool:
            return self, _unknown("ブロッカー適格性の確認が真偽値ではありません")
        if not eligibility_verified:
            return self, _unknown("選択可能な能力と条件を確認できていません")
        if (not isinstance(selected_ids, tuple)
            or any(not isinstance(x, str) or not x.strip() for x in selected_ids)
            or len(set(selected_ids)) != len(selected_ids)):
            return self, _unknown("選択したクリーチャーが重複または不正です")
        if (not isinstance(forced_ids, tuple)
            or any(not isinstance(x, str) or not x.strip() for x in forced_ids)
            or len(set(forced_ids)) != len(forced_ids)
            or not set(forced_ids).issubset(selected_ids)):
            return self, _unknown("強制ブロック対象が不正、重複、または未選択です")
        phase = BlockPhase.RESOLVE if selected_ids else BlockPhase.COMPLETE
        return BlockFlow(self.attacker_id, phase, tuple(selected_ids), tuple(forced_ids)), _legal(
            "選択した能力使用クリーチャーを記録しました")

    def resolve_selected_ability(self, creature_id: str, *,
                                 resolution_confirmed: bool,
                                 target_changed_to: str | None,
                                 target_change_is_blocker: bool):
        if self.phase is not BlockPhase.RESOLVE:
            return self, _unknown("選択能力の解決段階ではありません")
        if not isinstance(creature_id, str) or not creature_id.strip():
            return self, _unknown("選択能力のクリーチャーIDが不正です")
        if type(resolution_confirmed) is not bool:
            return self, _unknown("能力の解決確認が真偽値ではありません")
        if creature_id not in self.selected_ids or creature_id in self.resolved_ids:
            return self, _unknown("選択されていない、または解決済みの能力です")
        if not resolution_confirmed:
            return self, _unknown("能力の解決結果が確認できていません")
        if (target_changed_to is not None
            and (not isinstance(target_changed_to, str) or not target_changed_to.strip())):
            return self, _unknown("変更後の攻撃先が不正です")
        if type(target_change_is_blocker) is not bool:
            return self, _unknown("変更後の攻撃先がブロッカーか確認できていません")
        if target_changed_to is None and target_change_is_blocker:
            return self, _unknown("攻撃先変更なしでブロッカー指定だけが与えられています")
        resolved = self.resolved_ids + (creature_id,)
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
            "選択能力の解決結果を記録しました")

    def confirm_block_status(self, *, all_abilities_resolved: bool | None = None):
        if self.phase is not BlockPhase.COMPLETE:
            return self, _unknown("選択した能力がすべて解決していません")
        if type(all_abilities_resolved) is not bool:
            return self, _unknown("能力解決完了の確認が真偽値ではありません")
        if not all_abilities_resolved:
            return self, _unknown("能力解決の完了を確認できていません")
        return self, _legal("攻撃がブロックされたかどうかを確定しました")


def _legal(reason):
    return RuleDecision(DecisionStatus.LEGAL, reason, SOURCE)


def _unknown(reason):
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)

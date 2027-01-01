"""Attack-end step sequencing from Comprehensive Game Rules Ver.1.55, 510.1-510.2.

This immutable adapter records ordering only. Caller acknowledgements are not
trusted provenance and cannot authorize live GameState transitions. Trigger
discovery, effect execution, and effect expiry must be independently verified.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 510.1-510.2"


class AttackEndPhase(str, Enum):
    COLLECT_TRIGGERS = "collect_triggers"
    RESOLVE_TURN_PLAYER = "resolve_turn_player"
    RESOLVE_NON_TURN_PLAYER = "resolve_non_turn_player"
    EXPIRE_COMBAT_EFFECTS = "expire_combat_effects"
    COMPLETE = "complete"


@dataclass(frozen=True)
class AttackEndFlow:
    phase: AttackEndPhase = AttackEndPhase.COLLECT_TRIGGERS
    turn_effect_ids: tuple[str, ...] = ()
    non_turn_effect_ids: tuple[str, ...] = ()
    resolved_turn_ids: tuple[str, ...] = ()
    resolved_non_turn_ids: tuple[str, ...] = ()
    resolving_id: str | None = None

    def collect_triggers(self, turn_effect_ids: tuple[str, ...],
                         non_turn_effect_ids: tuple[str, ...], *,
                         detection_complete: bool):
        if self.phase is not AttackEndPhase.COLLECT_TRIGGERS:
            return self, _unknown("攻撃終了時の誘発収集段階ではありません")
        if type(detection_complete) is not bool or detection_complete is not True:
            return self, _unknown("攻撃終了時能力の検出完了を確認できていません")
        if (type(turn_effect_ids) is not tuple
                or type(non_turn_effect_ids) is not tuple
                or any(not isinstance(x, str) or not x.strip()
                       for x in turn_effect_ids + non_turn_effect_ids)):
            return self, _unknown("誘発効果IDコレクションまたはIDが不正です")
        all_ids = turn_effect_ids + non_turn_effect_ids
        if len(set(all_ids)) != len(all_ids):
            return self, _unknown("誘発効果IDが重複しています")
        if turn_effect_ids:
            phase = AttackEndPhase.RESOLVE_TURN_PLAYER
        elif non_turn_effect_ids:
            phase = AttackEndPhase.RESOLVE_NON_TURN_PLAYER
        else:
            phase = AttackEndPhase.EXPIRE_COMBAT_EFFECTS
        return AttackEndFlow(phase, turn_effect_ids, non_turn_effect_ids), _legal(
            "攻撃終了時の誘発を記録しました")

    def start_effect(self, effect_id: str):
        if self.resolving_id is not None:
            return self, _unknown("現在の効果の解決中です")
        if self.phase is AttackEndPhase.RESOLVE_TURN_PLAYER:
            candidates = tuple(x for x in self.turn_effect_ids if x not in self.resolved_turn_ids)
        elif self.phase is AttackEndPhase.RESOLVE_NON_TURN_PLAYER:
            candidates = tuple(x for x in self.non_turn_effect_ids if x not in self.resolved_non_turn_ids)
        else:
            return self, _unknown("攻撃終了時能力を解決する段階ではありません")
        if not isinstance(effect_id, str) or effect_id not in candidates:
            return self, _unknown("この段階で解決できない効果です")
        return AttackEndFlow(self.phase, self.turn_effect_ids, self.non_turn_effect_ids,
                             self.resolved_turn_ids, self.resolved_non_turn_ids,
                             effect_id), _legal("攻撃終了時能力の解決を開始しました")

    def finish_effect(self, effect_id: str, *, resolution_confirmed: bool,
                      newly_triggered_turn_ids: tuple[str, ...] = (),
                      newly_triggered_non_turn_ids: tuple[str, ...] = ()):
        if (self.phase not in (AttackEndPhase.RESOLVE_TURN_PLAYER,
                                AttackEndPhase.RESOLVE_NON_TURN_PLAYER)
                or self.resolving_id is None):
            return self, _unknown("攻撃終了時能力の解決中状態ではありません")
        if self.resolving_id != effect_id:
            return self, _unknown("解決中の効果IDと一致しません")
        if type(resolution_confirmed) is not bool or resolution_confirmed is not True:
            return self, _unknown("効果の解決完了を確認できていません")
        if (type(newly_triggered_turn_ids) is not tuple
                or type(newly_triggered_non_turn_ids) is not tuple
                or any(not isinstance(x, str) or not x.strip()
                       for x in newly_triggered_turn_ids + newly_triggered_non_turn_ids)):
            return self, _unknown("新たな誘発効果IDコレクションまたはIDが不正です")
        additions = newly_triggered_turn_ids + newly_triggered_non_turn_ids
        if len(set(additions)) != len(additions):
            return self, _unknown("新たな誘発効果IDが重複しています")
        if set(additions) & (set(self.turn_effect_ids) | set(self.non_turn_effect_ids)):
            return self, _unknown("既存の誘発効果IDと重複しています")
        turns = self.turn_effect_ids
        non_turns = self.non_turn_effect_ids
        resolved_turn = self.resolved_turn_ids
        resolved_non_turn = self.resolved_non_turn_ids
        if self.phase is AttackEndPhase.RESOLVE_TURN_PLAYER:
            resolved_turn += (effect_id,)
        else:
            resolved_non_turn += (effect_id,)
        turns += newly_triggered_turn_ids
        non_turns += newly_triggered_non_turn_ids
        if self.phase is AttackEndPhase.RESOLVE_TURN_PLAYER:
            phase = (AttackEndPhase.RESOLVE_TURN_PLAYER
                     if len(resolved_turn) < len(turns)
                     else AttackEndPhase.RESOLVE_NON_TURN_PLAYER if non_turns
                     else AttackEndPhase.EXPIRE_COMBAT_EFFECTS)
        else:
            # Any new turn-player triggers take priority before remaining non-turn effects.
            phase = (AttackEndPhase.RESOLVE_TURN_PLAYER
                     if len(resolved_turn) < len(turns)
                     else AttackEndPhase.RESOLVE_NON_TURN_PLAYER
                     if len(resolved_non_turn) < len(non_turns)
                     else AttackEndPhase.EXPIRE_COMBAT_EFFECTS)
        return AttackEndFlow(phase, turns, non_turns, resolved_turn,
                             resolved_non_turn), _legal("攻撃終了時能力の解決を記録しました")

    def expire_combat_effects(self, *, all_attack_and_block_effects_expired: bool):
        if self.phase is not AttackEndPhase.EXPIRE_COMBAT_EFFECTS or self.resolving_id is not None:
            return self, _unknown("攻撃・ブロック中効果を消滅させる段階ではありません")
        if (type(all_attack_and_block_effects_expired) is not bool
                or all_attack_and_block_effects_expired is not True):
            return self, _unknown("攻撃中・ブロック中の効果がすべて消滅したことを確認できていません")
        return AttackEndFlow(AttackEndPhase.COMPLETE, self.turn_effect_ids,
                             self.non_turn_effect_ids, self.resolved_turn_ids,
                             self.resolved_non_turn_ids), _legal(
                                 "攻撃中・ブロック中の効果の消滅を記録しました")


def _legal(reason):
    return RuleDecision(DecisionStatus.LEGAL, reason, SOURCE)


def _unknown(reason):
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)

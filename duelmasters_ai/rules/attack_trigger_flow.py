"""Attack-declaration trigger ordering from Comprehensive Game Rules Ver.1.55, 506.3a-e.

Caller supplies triggers detected from the declaration-time snapshot and current
non-turn-player eligibility. This module orders declarations/resolutions only.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 506.3a-e"


class AttackTriggerPhase(str, Enum):
    TURN_PLAYER_DECLARATIONS = "turn_player_declarations"
    TURN_PLAYER_EFFECTS = "turn_player_effects"
    NON_TURN_PLAYER_DECLARATIONS = "non_turn_player_declarations"
    NON_TURN_PLAYER_EFFECTS = "non_turn_player_effects"
    COMPLETE = "complete"


@dataclass(frozen=True)
class AttackTriggerFlow:
    turn_player_id: str
    non_turn_player_id: str
    phase: AttackTriggerPhase = AttackTriggerPhase.TURN_PLAYER_DECLARATIONS
    turn_effects: tuple[str, ...] = ()
    non_turn_effects: tuple[str, ...] = ()
    resolved_turn: tuple[str, ...] = ()
    resolved_non_turn: tuple[str, ...] = ()
    resolving_id: str | None = None
    turn_interrupts: tuple[str, ...] = ()
    declaration_snapshot_verified: bool = False

    def __post_init__(self):
        if not self.turn_player_id.strip() or not self.non_turn_player_id.strip():
            raise ValueError("プレイヤーIDは空にできません")
        if self.turn_player_id == self.non_turn_player_id:
            raise ValueError("両プレイヤーは異なる必要があります")

    def confirm_attack_snapshot(self, *, snapshot_verified: bool):
        if self.phase is not AttackTriggerPhase.TURN_PLAYER_DECLARATIONS:
            return self, _unknown("攻撃宣言時の特性確認を行う段階ではありません")
        if not snapshot_verified:
            return self, _unknown("506.3aの攻撃クリーチャー指定時点の特性確認が未完了です")
        return AttackTriggerFlow(self.turn_player_id, self.non_turn_player_id,
                                 self.phase, self.turn_effects, self.non_turn_effects,
                                 declaration_snapshot_verified=True), _legal(
                                     "攻撃宣言時点の特性スナップショットを確認しました")

    def declare_optional(self, player_id: str, effect_ids: tuple[str, ...], *,
                         declarations_verified: bool):
        expected = (self.turn_player_id if self.phase is AttackTriggerPhase.TURN_PLAYER_DECLARATIONS
                    else self.non_turn_player_id if self.phase is AttackTriggerPhase.NON_TURN_PLAYER_DECLARATIONS
                    else None)
        if expected is None or player_id != expected:
            return self, _unknown("任意使用の宣言を行う段階またはプレイヤーではありません")
        if not declarations_verified:
            return self, _unknown("使用宣言の確認が完了していません")
        if self.phase is AttackTriggerPhase.TURN_PLAYER_DECLARATIONS and not self.declaration_snapshot_verified:
            return self, _unknown("506.3aの攻撃宣言時点の特性確認が必要です")
        if (not isinstance(effect_ids, tuple)
                or any(not isinstance(x, str) or not x.strip() for x in effect_ids)
                or len(set(effect_ids)) != len(effect_ids)):
            return self, _unknown("効果IDが重複または不正です")
        if self.phase is AttackTriggerPhase.TURN_PLAYER_DECLARATIONS:
            flow = AttackTriggerFlow(self.turn_player_id, self.non_turn_player_id,
                                     AttackTriggerPhase.TURN_PLAYER_EFFECTS,
                                     effect_ids, self.non_turn_effects,
                                     declaration_snapshot_verified=True)
        else:
            phase = (AttackTriggerPhase.NON_TURN_PLAYER_EFFECTS if effect_ids
                     else AttackTriggerPhase.COMPLETE)
            flow = AttackTriggerFlow(self.turn_player_id, self.non_turn_player_id, phase,
                                     self.turn_effects, effect_ids,
                                     self.resolved_turn, (),
                                     declaration_snapshot_verified=True)
        return flow, _legal("任意使用の宣言段階を完了しました")

    def start_effect(self, effect_id: str):
        if not isinstance(effect_id, str) or not effect_id.strip():
            return self, _unknown("効果IDが空または不正です")
        if self.resolving_id is not None:
            return self, _unknown("現在の効果の解決中です")
        if self.phase is AttackTriggerPhase.TURN_PLAYER_EFFECTS:
            candidates = tuple(x for x in self.turn_effects if x not in self.resolved_turn)
            owner = self.turn_player_id
        elif self.phase is AttackTriggerPhase.NON_TURN_PLAYER_EFFECTS:
            candidates = (self.turn_interrupts if self.turn_interrupts else
                          tuple(x for x in self.non_turn_effects if x not in self.resolved_non_turn))
            owner = self.turn_player_id if self.turn_interrupts else self.non_turn_player_id
        else:
            return self, _unknown("誘発効果を解決する段階ではありません")
        if effect_id not in candidates:
            return self, _unknown("現在選べない効果です")
        return AttackTriggerFlow(self.turn_player_id, self.non_turn_player_id, self.phase,
                                 self.turn_effects, self.non_turn_effects,
                                 self.resolved_turn, self.resolved_non_turn,
                                 effect_id, self.turn_interrupts,
                                 self.declaration_snapshot_verified), _legal(
                                     f"{owner}側の効果解決を開始しました")

    def finish_effect(self, effect_id: str, *, resolution_confirmed: bool,
                      new_turn_effect_ids: tuple[str, ...] = ()):
        if self.resolving_id != effect_id:
            return self, _unknown("解決中の効果IDと一致しません")
        if not resolution_confirmed:
            return self, _unknown("効果の解決完了を確認できていません")
        if (not isinstance(new_turn_effect_ids, tuple)
                or any(not isinstance(x, str) or not x.strip()
                       for x in new_turn_effect_ids)
                or len(set(new_turn_effect_ids)) != len(new_turn_effect_ids)):
            return self, _unknown("新たなターンプレイヤー効果IDが不正です")
        resolved_turn, resolved_non_turn = self.resolved_turn, self.resolved_non_turn
        interrupts = self.turn_interrupts
        if self.phase is AttackTriggerPhase.TURN_PLAYER_EFFECTS:
            resolved_turn += (effect_id,)
        elif interrupts:
            interrupts = tuple(x for x in interrupts if x != effect_id)
            resolved_turn += (effect_id,)
        else:
            resolved_non_turn += (effect_id,)
        interrupts += tuple(x for x in new_turn_effect_ids
                            if x not in resolved_turn and x not in interrupts and x != effect_id)
        return AttackTriggerFlow(self.turn_player_id, self.non_turn_player_id, self.phase,
                                 self.turn_effects, self.non_turn_effects,
                                 resolved_turn, resolved_non_turn, None, interrupts,
                                 self.declaration_snapshot_verified), _legal(
                                     "効果解決とターンプレイヤー側の割り込みを記録しました")

    def advance(self, *, current_group_complete: bool):
        if not current_group_complete or self.resolving_id is not None:
            return self, _unknown("現在の効果群が完了していません")
        if self.phase is AttackTriggerPhase.TURN_PLAYER_EFFECTS:
            if len(self.resolved_turn) != len(self.turn_effects):
                return self, _unknown("ターンプレイヤーの待機効果が残っています")
            phase = AttackTriggerPhase.NON_TURN_PLAYER_DECLARATIONS
        elif self.phase is AttackTriggerPhase.NON_TURN_PLAYER_EFFECTS:
            if self.turn_interrupts or len(self.resolved_non_turn) != len(self.non_turn_effects):
                return self, _unknown("待機効果が残っています")
            phase = AttackTriggerPhase.COMPLETE
        else:
            return self, _unknown("この段階では進行できません")
        return AttackTriggerFlow(self.turn_player_id, self.non_turn_player_id, phase,
                                 self.turn_effects, self.non_turn_effects,
                                 self.resolved_turn, self.resolved_non_turn,
                                 declaration_snapshot_verified=self.declaration_snapshot_verified), _legal(
                                     "次の攻撃処理段階へ進めます")


def _legal(reason):
    return RuleDecision(DecisionStatus.LEGAL, reason, SOURCE)


def _unknown(reason):
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)

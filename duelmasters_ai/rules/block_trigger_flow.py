"""Block-event trigger ordering from Comprehensive Game Rules Ver.1.55, 507.3d-g.

This module orders caller-detected triggers. It does not discover or execute them.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 507.3d-g"


class BlockTriggerPhase(str, Enum):
    TURN_PLAYER_DECLARATIONS = "turn_player_declarations"
    TURN_PLAYER_EFFECTS = "turn_player_effects"
    NON_TURN_PLAYER_DECLARATIONS = "non_turn_player_declarations"
    NON_TURN_PLAYER_EFFECTS = "non_turn_player_effects"
    COMPLETE = "complete"


@dataclass(frozen=True)
class BlockTriggerFlow:
    turn_player_id: str
    non_turn_player_id: str
    phase: BlockTriggerPhase = BlockTriggerPhase.TURN_PLAYER_DECLARATIONS
    turn_effects: tuple[str, ...] = ()
    non_turn_effects: tuple[str, ...] = ()
    resolved_turn: tuple[str, ...] = ()
    resolved_non_turn: tuple[str, ...] = ()
    resolving_id: str | None = None
    turn_interrupts: tuple[str, ...] = ()

    def __post_init__(self):
        if any(not isinstance(value, str) or not value.strip()
               for value in (self.turn_player_id, self.non_turn_player_id)):
            raise ValueError("プレイヤーIDは空でない文字列である必要があります")
        if self.turn_player_id == self.non_turn_player_id:
            raise ValueError("両プレイヤーは異なる必要があります")

    def declare_optional(self, player_id: str, effect_ids: tuple[str, ...], *,
                         declarations_verified: bool):
        expected = (self.turn_player_id if self.phase is BlockTriggerPhase.TURN_PLAYER_DECLARATIONS
                    else self.non_turn_player_id if self.phase is BlockTriggerPhase.NON_TURN_PLAYER_DECLARATIONS
                    else None)
        if expected is None or player_id != expected:
            return self, _unknown("任意使用の宣言を行う段階またはプレイヤーではありません")
        if not declarations_verified:
            return self, _unknown("使用宣言の確認が完了していません")
        if not _valid_effect_ids(effect_ids):
            return self, _unknown("効果IDが重複または不正です")
        if self.phase is BlockTriggerPhase.TURN_PLAYER_DECLARATIONS:
            flow = BlockTriggerFlow(self.turn_player_id, self.non_turn_player_id,
                                    BlockTriggerPhase.TURN_PLAYER_EFFECTS,
                                    self.turn_effects, self.non_turn_effects)
        else:
            phase = (BlockTriggerPhase.NON_TURN_PLAYER_EFFECTS if self.non_turn_effects or effect_ids
                     else BlockTriggerPhase.COMPLETE)
            flow = BlockTriggerFlow(self.turn_player_id, self.non_turn_player_id, phase,
                                    self.turn_effects, self.non_turn_effects,
                                    self.resolved_turn, self.resolved_non_turn,
                                    None, self.turn_interrupts)
        return flow, _legal("任意使用の宣言を記録しました")

    def start_effect(self, effect_id: str):
        if self.resolving_id is not None:
            return self, _unknown("現在の効果の解決中です")
        if self.phase is BlockTriggerPhase.TURN_PLAYER_EFFECTS:
            candidates = tuple(x for x in self.turn_effects if x not in self.resolved_turn)
            owner = self.turn_player_id
        elif self.phase is BlockTriggerPhase.NON_TURN_PLAYER_EFFECTS:
            candidates = (self.turn_interrupts if self.turn_interrupts else
                          tuple(x for x in self.non_turn_effects if x not in self.resolved_non_turn))
            owner = self.turn_player_id if self.turn_interrupts else self.non_turn_player_id
        else:
            return self, _unknown("誘発効果を解決する段階ではありません")
        if effect_id not in candidates:
            return self, _unknown("現在選べない効果です")
        return BlockTriggerFlow(self.turn_player_id, self.non_turn_player_id, self.phase,
                                self.turn_effects, self.non_turn_effects,
                                self.resolved_turn, self.resolved_non_turn,
                                effect_id, self.turn_interrupts), _legal("効果の解決を開始しました")

    def finish_effect(self, effect_id: str, *, resolution_confirmed: bool,
                      new_turn_effect_ids: tuple[str, ...] = ()):
        if self.resolving_id != effect_id:
            return self, _unknown("解決中の効果IDと一致しません")
        if not resolution_confirmed:
            return self, _unknown("効果の解決完了を確認できていません")
        if not _valid_effect_ids(new_turn_effect_ids):
            return self, _unknown("新たなターンプレイヤー効果IDが不正です")
        if self.phase is BlockTriggerPhase.TURN_PLAYER_EFFECTS:
            resolved_non_turn = self.resolved_non_turn
            resolved_turn = self.resolved_turn + (effect_id,)
            flow = BlockTriggerFlow(self.turn_player_id, self.non_turn_player_id,
                                    self.phase, self.turn_effects, self.non_turn_effects,
                                    resolved_turn, self.resolved_non_turn, None,
                                    self.turn_interrupts)
        else:
            resolved_non_turn = self.resolved_non_turn
            if self.turn_interrupts:
                remaining_interrupts = tuple(x for x in self.turn_interrupts if x != effect_id)
                resolved_turn = self.resolved_turn + (effect_id,)
            else:
                remaining_interrupts = ()
                resolved_turn = self.resolved_turn
                resolved_non_turn = self.resolved_non_turn + (effect_id,)
            if not self.turn_interrupts:
                resolved_non_turn = self.resolved_non_turn + (effect_id,)
            remaining_interrupts += tuple(x for x in new_turn_effect_ids
                                           if x not in self.resolved_turn and x != effect_id)
            flow = BlockTriggerFlow(self.turn_player_id, self.non_turn_player_id,
                                    self.phase, self.turn_effects, self.non_turn_effects,
                                    resolved_turn, resolved_non_turn, None,
                                    remaining_interrupts)
        return flow, _legal("効果解決と誘発割り込みを記録しました")

    def advance(self, *, current_group_complete: bool):
        if not current_group_complete or self.resolving_id is not None:
            return self, _unknown("現在の効果群が完了していません")
        if self.phase is BlockTriggerPhase.TURN_PLAYER_EFFECTS:
            if len(self.resolved_turn) != len(self.turn_effects):
                return self, _unknown("ターンプレイヤーの待機効果が残っています")
            phase = BlockTriggerPhase.NON_TURN_PLAYER_DECLARATIONS
        elif self.phase is BlockTriggerPhase.NON_TURN_PLAYER_EFFECTS:
            if self.turn_interrupts or len(self.resolved_non_turn) != len(self.non_turn_effects):
                return self, _unknown("待機効果が残っています")
            phase = BlockTriggerPhase.COMPLETE
        else:
            return self, _unknown("この段階では進行できません")
        return BlockTriggerFlow(self.turn_player_id, self.non_turn_player_id, phase,
                                self.turn_effects, self.non_turn_effects,
                                self.resolved_turn, self.resolved_non_turn), _legal(
            "次のプレイヤーの処理段階へ進みました")


def _valid_effect_ids(effect_ids):
    return (
        isinstance(effect_ids, tuple)
        and all(isinstance(value, str) and value.strip() for value in effect_ids)
        and len(effect_ids) == len(set(effect_ids))
    )


def _legal(reason):
    return RuleDecision(DecisionStatus.LEGAL, reason, SOURCE)


def _unknown(reason):
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)

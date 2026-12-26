"""Waiting-effect priority gate for Comprehensive Game Rules Ver.1.55 101.4a-101.4c.

This module schedules already-detected effects. It does not discover triggers,
interpret card text, or execute effects. Unknown controller/type data fails closed.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 101.4-101.4c"


class WaitingEffectKind(str, Enum):
    SHIELD_TRIGGER = "shield_trigger"
    OTHER = "other"


@dataclass(frozen=True)
class WaitingEffect:
    effect_id: str
    controller_id: str
    kind: WaitingEffectKind


@dataclass(frozen=True)
class EffectPriorityState:
    turn_player_id: str
    non_turn_player_id: str
    pending: tuple[WaitingEffect, ...] = ()
    current_effect_id: str | None = None
    resolved_effect_ids: tuple[str, ...] = ()

    def enqueue(
        self,
        effects: tuple[WaitingEffect, ...],
        *,
        detection_complete: bool,
    ) -> tuple["EffectPriorityState", RuleDecision]:
        if (not isinstance(self.turn_player_id, str) or not self.turn_player_id.strip()
            or not isinstance(self.non_turn_player_id, str) or not self.non_turn_player_id.strip()
            or self.turn_player_id == self.non_turn_player_id):
            return self, _unknown("ターン・プレイヤーと非ターン・プレイヤーを一意に確認できません")
        if type(detection_complete) is not bool or not detection_complete:
            return self, _unknown("新たな待機効果の検出が完了していません")
        if not isinstance(effects, tuple) or any(
            not isinstance(effect, WaitingEffect)
            or not isinstance(effect.effect_id, str) or not effect.effect_id.strip()
            or not isinstance(effect.controller_id, str) or not effect.controller_id.strip()
            or not isinstance(effect.kind, WaitingEffectKind)
            or effect.controller_id not in (self.turn_player_id, self.non_turn_player_id)
            for effect in effects
        ):
            return self, _unknown("待機効果のID・コントローラー・種別が未確認または不正です")
        known_ids = {
            effect.effect_id for effect in self.pending
        } | set(self.resolved_effect_ids)
        if self.current_effect_id is not None:
            known_ids.add(self.current_effect_id)
        incoming_ids = tuple(effect.effect_id for effect in effects)
        if len(set(incoming_ids)) != len(incoming_ids) or known_ids.intersection(incoming_ids):
            return self, _unknown("待機効果IDが重複しています")
        return EffectPriorityState(
            self.turn_player_id,
            self.non_turn_player_id,
            self.pending + effects,
            self.current_effect_id,
            self.resolved_effect_ids,
        ), _legal("検出済みの効果を待機列へ追加しました。現在の効果は中断しません")

    def eligible_effect_ids(self) -> tuple[str, ...]:
        """Return the player-choice tier permitted by 101.4a-c.

        The controller may choose any effect within the returned tier.
        """
        if self.current_effect_id is not None or not self.pending:
            return ()
        shield = tuple(
            effect for effect in self.pending
            if effect.kind is WaitingEffectKind.SHIELD_TRIGGER
        )
        if shield:
            turn = tuple(e.effect_id for e in shield if e.controller_id == self.turn_player_id)
            nonturn = tuple(e.effect_id for e in shield if e.controller_id != self.turn_player_id)
            return turn if turn else nonturn
        turn = tuple(
            effect.effect_id for effect in self.pending
            if effect.controller_id == self.turn_player_id
        )
        if turn:
            return turn
        return tuple(effect.effect_id for effect in self.pending)

    def begin_effect(
        self, effect_id: str
    ) -> tuple["EffectPriorityState", RuleDecision]:
        if self.current_effect_id is not None:
            return self, _unknown("別の効果を解決中です。効果の割り込みはできません")
        if not isinstance(effect_id, str) or effect_id not in self.eligible_effect_ids():
            return self, _unknown("101.4の優先順位またはプレイヤーの選択範囲外です")
        return EffectPriorityState(
            self.turn_player_id,
            self.non_turn_player_id,
            self.pending,
            effect_id,
            self.resolved_effect_ids,
        ), _legal("優先順位に従って効果の解決を開始しました")

    def complete_effect(
        self, *, resolution_complete: bool
    ) -> tuple["EffectPriorityState", RuleDecision]:
        if self.current_effect_id is None:
            return self, _unknown("現在解決中の効果がありません")
        if type(resolution_complete) is not bool or not resolution_complete:
            return self, _unknown("現在の効果が完全に解決したことを確認できません")
        completed_id = self.current_effect_id
        pending = tuple(
            effect for effect in self.pending if effect.effect_id != completed_id
        )
        return EffectPriorityState(
            self.turn_player_id,
            self.non_turn_player_id,
            pending,
            None,
            self.resolved_effect_ids + (completed_id,),
        ), _legal("現在の効果を完了しました。次の効果は101.4の優先順位で選択します")


def _legal(reason: str) -> RuleDecision:
    return RuleDecision(DecisionStatus.LEGAL, reason, SOURCE)


def _unknown(reason: str) -> RuleDecision:
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)

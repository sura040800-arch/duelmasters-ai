"""Resolution-scope gates for Comprehensive Rules 101.4d-101.4f.

These records preserve the parent effect while an instructed card effect or
an effect-generated battle is processed. They do not parse card text or
execute the nested effect/battle.
"""
from dataclasses import dataclass
from enum import Enum
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.54 101.4d-101.4f"

class NestedActionKind(str, Enum):
    REPLACEMENT = "replacement"
    OTHER_EFFECT = "other_effect"
    EFFECT_GENERATED_BATTLE = "effect_generated_battle"
    BATTLE_TRIGGER = "battle_trigger"

class ResolutionPhase(str, Enum):
    EFFECT_ACTIVE = "effect_active"
    BATTLE_ACTIVE = "battle_active"
    BATTLE_TRIGGERS = "battle_triggers"
    EFFECT_RESUMABLE = "effect_resumable"
    COMPLETE = "complete"

@dataclass(frozen=True)
class EffectResolutionScope:
    effect_id: str
    phase: ResolutionPhase = ResolutionPhase.EFFECT_ACTIVE
    battle_id: str | None = None
    battle_triggers_complete: bool = False

    def authorize_nested_action(self, kind: NestedActionKind, *, explicitly_instructed: bool = False):
        if self.phase not in (ResolutionPhase.EFFECT_ACTIVE, ResolutionPhase.BATTLE_ACTIVE, ResolutionPhase.BATTLE_TRIGGERS):
            return _unknown("効果解決スコープが有効ではありません")
        if kind is NestedActionKind.REPLACEMENT:
            return _legal("置換効果は101.4dの割り込み禁止の例外です")
        if kind is NestedActionKind.OTHER_EFFECT:
            if explicitly_instructed:
                return _legal("効果の指示に含まれる他の効果として処理できます")
            return RuleDecision(DecisionStatus.ILLEGAL, "101.4dにより、指示されていない他の効果は割り込めません", SOURCE)
        if kind is NestedActionKind.EFFECT_GENERATED_BATTLE:
            if self.phase is not ResolutionPhase.EFFECT_ACTIVE or self.battle_id is not None:
                return _unknown("この効果から新しいバトルを開始できる状態ではありません")
            return _legal("効果の一部としてバトルを開始できます")
        if kind is NestedActionKind.BATTLE_TRIGGER:
            if self.phase is not ResolutionPhase.BATTLE_ACTIVE or not self.battle_id:
                return _unknown("効果によって発生したバトル中の誘発能力であることを確認できません")
            return _legal("101.4fによりバトル中の誘発能力を直ちに処理できます")
        return _unknown("処理種別を確認できません")

    def begin_effect_generated_battle(self, battle_id: str):
        decision = self.authorize_nested_action(NestedActionKind.EFFECT_GENERATED_BATTLE)
        if decision.status is not DecisionStatus.LEGAL or not battle_id.strip():
            return decision if decision.status is not DecisionStatus.LEGAL else _unknown("バトルIDがありません"), self
        return _legal("効果の一部としてバトルを開始しました"), EffectResolutionScope(self.effect_id, ResolutionPhase.BATTLE_ACTIVE, battle_id, False)

    def begin_battle_triggers(self, *, detection_complete: bool):
        if self.phase is not ResolutionPhase.BATTLE_ACTIVE or not self.battle_id or not detection_complete:
            return _unknown("バトル誘発能力の検出完了を確認できません"), self
        return _legal("バトル誘発能力の即時処理段階に入りました"), EffectResolutionScope(self.effect_id, ResolutionPhase.BATTLE_TRIGGERS, self.battle_id, False)

    def finish_battle_triggers(self, *, all_resolved: bool):
        if self.phase is not ResolutionPhase.BATTLE_TRIGGERS or not all_resolved:
            return _unknown("バトル誘発能力がすべて解決したことを確認できません"), self
        return _legal("バトル誘発能力の処理完了を記録しました"), EffectResolutionScope(self.effect_id, ResolutionPhase.EFFECT_RESUMABLE, self.battle_id, True)

    def finish_battle(self, *, battle_complete: bool):
        if self.phase is not ResolutionPhase.EFFECT_RESUMABLE or not self.battle_triggers_complete or not battle_complete:
            return _unknown("バトルと誘発能力の処理完了を確認できません"), self
        return _legal("バトル終了後、親効果の続きへ戻れます"), EffectResolutionScope(self.effect_id, ResolutionPhase.EFFECT_ACTIVE, None, False)

    def finish_effect(self, *, effect_complete: bool):
        if self.phase is not ResolutionPhase.EFFECT_ACTIVE or not effect_complete:
            return _unknown("親効果の処理完了を確認できません"), self
        return _legal("親効果の処理完了を記録しました"), EffectResolutionScope(self.effect_id, ResolutionPhase.COMPLETE, None, False)

def _legal(reason):
    return RuleDecision(DecisionStatus.LEGAL, reason, SOURCE)

def _unknown(reason):
    return RuleDecision(DecisionStatus.UNKNOWN, reason, SOURCE)
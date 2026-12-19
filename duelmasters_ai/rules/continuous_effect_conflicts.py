"""Rule 608.4-608.5 handling for mutually suppressing abilities.

Inputs are explicit, already-verified relationships. This module does not parse
card text or discover suppression targets. Ambiguous/mixed ordering is UNKNOWN.
"""
from dataclasses import dataclass
from enum import Enum

from .status import DecisionStatus, RuleDecision


class SuppressionSourceKind(str, Enum):
    BATTLEFIELD_ELEMENT = "battlefield_element"
    RESOLVED_SPELL_ABILITY = "resolved_spell_ability"


@dataclass(frozen=True)
class AbilitySuppressionEffect:
    effect_id: str
    source_id: str
    source_kind: SuppressionSourceKind
    source_order: int
    suppresses_ability_ids: tuple[str, ...]
    generating_ability_id: str | None = None

    def validate(self) -> tuple[str, ...]:
        errors: list[str] = []
        if not self.effect_id.strip() or not self.source_id.strip():
            errors.append("effect_id と source_id は空にできません")
        if self.source_order < 0:
            errors.append("source_order は 0 以上である必要があります")
        if any(not item.strip() for item in self.suppresses_ability_ids):
            errors.append("suppress target に空の ability_id は指定できません")
        if len(self.suppresses_ability_ids) != len(set(self.suppresses_ability_ids)):
            errors.append("suppress target が重複しています")
        return tuple(errors)


@dataclass(frozen=True)
class SuppressionResolution:
    decision: RuleDecision
    active_effect_id: str | None
    ignored_effect_id: str | None
    ignored_ability_ids: tuple[str, ...]


def resolve_self_suppression(
    effect: AbilitySuppressionEffect,
) -> SuppressionResolution:
    """608.4: an effect may ignore the ability that generated it."""
    if effect.validate():
        return SuppressionResolution(
            RuleDecision(DecisionStatus.UNKNOWN, "; ".join(effect.validate()), "608.4"),
            None, None, (),
        )
    generated = effect.generating_ability_id
    ignored = (generated,) if generated and generated in effect.suppresses_ability_ids else ()
    return SuppressionResolution(
        RuleDecision(DecisionStatus.LEGAL, "608.4の自己能力無視を反映", "608.4"),
        effect.effect_id, None, ignored,
    )


def resolve_mutual_suppression(
    first: AbilitySuppressionEffect,
    second: AbilitySuppressionEffect,
) -> SuppressionResolution:
    """608.5: keep the earlier qualifying source and ignore the other effect."""
    for effect in (first, second):
        errors = effect.validate()
        if errors:
            return SuppressionResolution(
                RuleDecision(DecisionStatus.UNKNOWN, "; ".join(errors), "608.5"),
                None, None, (),
            )
    mutual = (
        second.generating_ability_id in first.suppresses_ability_ids
        and first.generating_ability_id in second.suppresses_ability_ids
        and first.generating_ability_id is not None
        and second.generating_ability_id is not None
    )
    if not mutual:
        return SuppressionResolution(
            RuleDecision(DecisionStatus.UNKNOWN, "相互に無視し合う関係が確認できません", "608.5"),
            None, None, (),
        )
    if first.source_kind is not second.source_kind:
        return SuppressionResolution(
            RuleDecision(DecisionStatus.UNKNOWN, "異なる発生源種別の優先関係は未対応", "608.5"),
            None, None, (),
        )
    if first.source_order == second.source_order:
        return SuppressionResolution(
            RuleDecision(DecisionStatus.UNKNOWN, "発生順序が同順位で優先を決定できません", "608.5"),
            None, None, (),
        )
    winner, loser = (first, second) if first.source_order < second.source_order else (second, first)
    return SuppressionResolution(
        RuleDecision(DecisionStatus.LEGAL, "608.5により先行する発生源を優先", "608.5"),
        winner.effect_id,
        loser.effect_id,
        (loser.generating_ability_id,),
    )

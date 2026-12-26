"""Event-time ability snapshots built from verified static-effect projections.

The snapshot freezes the effective ability identifiers at the event boundary.
It deliberately accepts only explicit, already-interpreted effect predicates;
it does not parse card text or infer whether an effect applies.
"""
from dataclasses import dataclass, field

from duelmasters_ai.game.static_continuous_effects import (
    AbilityModifier,
    ElementCharacteristics,
    StaticContinuousEffect,
    project_static_abilities,
)
from .status import DecisionStatus, RuleDecision

SOURCE = "総合ゲームルール Ver.1.55 608.1-608.3 / 506.3a"

# In-process provenance marker: snapshots must be issued by this module's
# validated factory, not assembled directly by a caller.
_SNAPSHOT_VERIFICATION_TOKEN = object()


@dataclass(frozen=True)
class AbilityEventSnapshot:
    subject_instance_id: str
    event_id: str
    effective_ability_ids: frozenset[str]
    applied_effect_ids: tuple[str, ...]
    _verification_token: object | None = field(default=None, repr=False, compare=False)

    def is_verified(self) -> bool:
        return self._verification_token is _SNAPSHOT_VERIFICATION_TOKEN

    def has_ability(self, ability_id: str) -> bool | None:
        if not isinstance(ability_id, str) or not ability_id.strip():
            return None
        return ability_id in self.effective_ability_ids


@dataclass(frozen=True)
class AbilitySnapshotResult:
    decision: RuleDecision
    snapshot: AbilityEventSnapshot | None = None


def snapshot_effective_abilities(
    *,
    subject_instance_id: str,
    event_id: str,
    base_ability_ids: frozenset[str],
    element: ElementCharacteristics,
    effects: tuple[StaticContinuousEffect, ...],
    source_zones: dict[str, str],
    modifiers: tuple[AbilityModifier, ...],
) -> AbilitySnapshotResult:
    """Freeze effective ability IDs at a rules-defined event boundary.

    All predicates, modifier amounts and source locations must come from a
    verified card/rule interpreter. Missing or conflicting information yields
    UNKNOWN rather than treating an ability as active or inactive.
    """
    if any(not isinstance(value, str) or not value.strip()
           for value in (subject_instance_id, event_id)):
        return AbilitySnapshotResult(RuleDecision(
            DecisionStatus.UNKNOWN, "能力スナップショットの対象またはイベントを特定できません", SOURCE
        ))
    if not isinstance(element, ElementCharacteristics) or element.instance_id != subject_instance_id:
        return AbilitySnapshotResult(RuleDecision(
            DecisionStatus.UNKNOWN, "能力対象と特性スナップショットが一致しません", SOURCE
        ))
    if not isinstance(base_ability_ids, frozenset) or any(
        not isinstance(value, str) or not value.strip() for value in base_ability_ids
    ):
        return AbilitySnapshotResult(RuleDecision(
            DecisionStatus.UNKNOWN, "印刷面の能力IDを検証できません", SOURCE
        ))
    if not isinstance(source_zones, dict) or any(
        not isinstance(key, str) or not key.strip()
        or not isinstance(value, str) or not value.strip()
        for key, value in source_zones.items()
    ):
        return AbilitySnapshotResult(RuleDecision(
            DecisionStatus.UNKNOWN, "継続効果の発生源ゾーンを検証できません", SOURCE
        ))
    try:
        projection = project_static_abilities(
            base_ability_ids=base_ability_ids,
            element=element,
            effects=effects,
            source_zones=source_zones,
            modifiers=modifiers,
        )
    except (TypeError, ValueError):
        projection = None
    if projection is None:
        return AbilitySnapshotResult(RuleDecision(
            DecisionStatus.UNKNOWN,
            "適用効果または能力変更の競合・不足があり、イベント時点の能力を確定できません",
            SOURCE,
        ))
    snapshot = AbilityEventSnapshot(
        subject_instance_id=subject_instance_id,
        event_id=event_id,
        effective_ability_ids=projection.effective_ability_ids,
        applied_effect_ids=projection.applied_effect_ids,
        _verification_token=_SNAPSHOT_VERIFICATION_TOKEN,
    )
    return AbilitySnapshotResult(RuleDecision(
        DecisionStatus.LEGAL,
        "検証済みの常在型継続効果からイベント時点の能力を固定しました",
        SOURCE,
    ), snapshot)

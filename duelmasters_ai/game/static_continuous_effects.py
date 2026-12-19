"""Dynamic applicability of static continuous effects (rules 608.1, 608.3a-c).

Effects are evaluated against the current board snapshot every time. Matching
effects are returned together; no one effect is frozen to the cards that matched
when its source entered play. This module does not infer predicates from text or
perform general characteristic-layer calculations.
"""
from dataclasses import dataclass
from enum import Enum


class CharacteristicCheckTiming(str, Enum):
    ZONE_ENTRY_CHARACTERISTICS = "zone_entry_characteristics"
    ENTERED_ZONE_TRIGGERS = "entered_zone_triggers"


@dataclass(frozen=True)
class ElementCharacteristics:
    instance_id: str
    zone_id: str
    civilizations: frozenset[str]
    card_types: frozenset[str]


@dataclass(frozen=True)
class StaticContinuousEffect:
    effect_id: str
    source_instance_id: str
    source_zone_id: str
    affected_zone_id: str
    required_civilizations: frozenset[str] = frozenset()
    required_card_types: frozenset[str] = frozenset()
    excluded_civilizations: frozenset[str] = frozenset()
    excluded_card_types: frozenset[str] = frozenset()

    def validate(self) -> tuple[str, ...]:
        errors: list[str] = []
        for field in ("effect_id", "source_instance_id", "source_zone_id", "affected_zone_id"):
            if not getattr(self, field).strip():
                errors.append(f"{field} は空にできません")
        if self.required_civilizations & self.excluded_civilizations:
            errors.append("同じ文明を必須かつ除外にはできません")
        if self.required_card_types & self.excluded_card_types:
            errors.append("同じカードタイプを必須かつ除外にはできません")
        return tuple(errors)

    def applies_to(
        self,
        element: ElementCharacteristics,
        *,
        source_current_zone_id: str | None,
    ) -> bool:
        if self.validate():
            return False
        if source_current_zone_id != self.source_zone_id:
            return False
        if element.zone_id != self.affected_zone_id:
            return False
        if self.required_civilizations and not (
            self.required_civilizations & element.civilizations
        ):
            return False
        if self.required_card_types and not (
            self.required_card_types & element.card_types
        ):
            return False
        if self.excluded_civilizations & element.civilizations:
            return False
        if self.excluded_card_types & element.card_types:
            return False
        return True


def applicable_static_effect_ids(
    effects: tuple[StaticContinuousEffect, ...],
    element: ElementCharacteristics,
    *,
    source_zones: dict[str, str],
) -> tuple[str, ...]:
    """Return every currently applicable static effect, in no priority order."""
    matches: list[str] = []
    seen: set[str] = set()
    for effect in effects:
        if effect.effect_id in seen:
            raise ValueError(f"effect_id が重複しています: {effect.effect_id}")
        seen.add(effect.effect_id)
        source_zone = source_zones.get(effect.source_instance_id)
        if effect.applies_to(element, source_current_zone_id=source_zone):
            matches.append(effect.effect_id)
    return tuple(matches)


def zone_entry_characteristics_are_ready(
    timing: CharacteristicCheckTiming,
) -> bool:
    """608.3c: characteristics are determined before enter-zone triggers."""
    return timing is CharacteristicCheckTiming.ENTERED_ZONE_TRIGGERS



@dataclass(frozen=True)
class PowerModifier:
    """A verified additive power change supplied by an effect interpreter.

    This record does not parse card text or decide whether an effect applies.
    Applicability is established separately by StaticContinuousEffect.
    """
    effect_id: str
    amount: int

    def validate(self) -> tuple[str, ...]:
        if not self.effect_id.strip():
            return ("effect_id は空にできません",)
        return ()


@dataclass(frozen=True)
class PowerProjection:
    base_power: int
    effective_power: int
    applied_effect_ids: tuple[str, ...]


def project_power(
    *,
    base_power: int | None,
    applicable_effect_ids: tuple[str, ...],
    modifiers: tuple[PowerModifier, ...],
) -> PowerProjection | None:
    """Project additive power modifiers simultaneously from a printed base.

    Returns None when base power is unknown or the supplied modifier set is
    incomplete/ambiguous. Additive changes commute, so no arbitrary ordering
    or layer precedence is introduced here.
    """
    if base_power is None:
        return None
    if len(applicable_effect_ids) != len(set(applicable_effect_ids)):
        return None
    by_id: dict[str, PowerModifier] = {}
    for modifier in modifiers:
        if modifier.validate() or modifier.effect_id in by_id:
            return None
        by_id[modifier.effect_id] = modifier
    if any(effect_id not in by_id for effect_id in applicable_effect_ids):
        return None
    total = sum(by_id[effect_id].amount for effect_id in applicable_effect_ids)
    return PowerProjection(
        base_power=base_power,
        effective_power=base_power + total,
        applied_effect_ids=applicable_effect_ids,
    )



def project_static_power(
    *,
    element: ElementCharacteristics,
    base_power: int | None,
    effects: tuple[StaticContinuousEffect, ...],
    source_zones: dict[str, str],
    modifiers: tuple[PowerModifier, ...],
) -> PowerProjection | None:
    """Evaluate current static-effect applicability, then project additive power.

    The caller must provide already verified effect predicates and modifier
    amounts. This function does not infer either from printed card text.
    """
    try:
        applicable = applicable_static_effect_ids(
            effects, element, source_zones=source_zones
        )
    except ValueError:
        return None
    return project_power(
        base_power=base_power,
        applicable_effect_ids=applicable,
        modifiers=modifiers,
    )

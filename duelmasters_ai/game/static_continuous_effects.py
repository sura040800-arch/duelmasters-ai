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

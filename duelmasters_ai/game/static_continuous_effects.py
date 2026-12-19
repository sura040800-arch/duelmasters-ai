"""Dynamic applicability of static continuous effects (rules 608.1, 608.3a-c).

Effects are evaluated against the current board snapshot every time. Matching
effects are returned together; no one effect is frozen to the cards that matched
when its source entered play. This module does not infer predicates from text or
perform general characteristic-layer calculations.
"""
from dataclasses import dataclass
from enum import Enum

from .card_definition import CardDefinition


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



@dataclass(frozen=True)
class AbilityModifier:
    """Explicit ability grants/removals supplied by a verified effect interpreter.

    Values are stable ability identifiers, not guessed keyword text.
    """
    effect_id: str
    grant_ability_ids: frozenset[str] = frozenset()
    remove_ability_ids: frozenset[str] = frozenset()

    def validate(self) -> tuple[str, ...]:
        errors: list[str] = []
        if not self.effect_id.strip():
            errors.append("effect_id は空にできません")
        if any(not value.strip() for value in self.grant_ability_ids):
            errors.append("付与する ability_id に空文字があります")
        if any(not value.strip() for value in self.remove_ability_ids):
            errors.append("無効化する ability_id に空文字があります")
        if self.grant_ability_ids & self.remove_ability_ids:
            errors.append("同一効果内で同じ能力を付与・無効化できません")
        return tuple(errors)


@dataclass(frozen=True)
class AbilityProjection:
    base_ability_ids: frozenset[str]
    effective_ability_ids: frozenset[str]
    applied_effect_ids: tuple[str, ...]


def project_abilities(
    *,
    base_ability_ids: frozenset[str],
    applicable_effect_ids: tuple[str, ...],
    modifiers: tuple[AbilityModifier, ...],
) -> AbilityProjection | None:
    """Project explicit ability grants/removals without inventing precedence.

    If simultaneously applicable effects both grant and remove the same
    ability, return None rather than choosing an unsupported order.
    """
    if any(not value.strip() for value in base_ability_ids):
        return None
    if len(applicable_effect_ids) != len(set(applicable_effect_ids)):
        return None
    by_id: dict[str, AbilityModifier] = {}
    for modifier in modifiers:
        if modifier.validate() or modifier.effect_id in by_id:
            return None
        by_id[modifier.effect_id] = modifier
    if any(effect_id not in by_id for effect_id in applicable_effect_ids):
        return None
    grants: set[str] = set()
    removals: set[str] = set()
    for effect_id in applicable_effect_ids:
        modifier = by_id[effect_id]
        grants.update(modifier.grant_ability_ids)
        removals.update(modifier.remove_ability_ids)
    if grants & removals:
        return None
    effective = (set(base_ability_ids) | grants) - removals
    return AbilityProjection(
        base_ability_ids=base_ability_ids,
        effective_ability_ids=frozenset(effective),
        applied_effect_ids=applicable_effect_ids,
    )


def project_static_abilities(
    *,
    base_ability_ids: frozenset[str],
    element: ElementCharacteristics,
    effects: tuple[StaticContinuousEffect, ...],
    source_zones: dict[str, str],
    modifiers: tuple[AbilityModifier, ...],
) -> AbilityProjection | None:
    """Evaluate current static applicability, then project explicit abilities."""
    try:
        applicable = applicable_static_effect_ids(
            effects, element, source_zones=source_zones
        )
    except ValueError:
        return None
    return project_abilities(
        base_ability_ids=base_ability_ids,
        applicable_effect_ids=applicable,
        modifiers=modifiers,
    )



@dataclass(frozen=True)
class StaticCharacteristicProjection:
    """Combined read-only projection; never mutates printed card data or GameState."""
    element_instance_id: str
    power: PowerProjection | None
    abilities: AbilityProjection | None
    applied_effect_ids: tuple[str, ...]


def project_static_characteristics(
    *,
    element: ElementCharacteristics,
    base_power: int | None,
    base_ability_ids: frozenset[str],
    effects: tuple[StaticContinuousEffect, ...],
    source_zones: dict[str, str],
    power_modifiers: tuple[PowerModifier, ...],
    ability_modifiers: tuple[AbilityModifier, ...],
) -> StaticCharacteristicProjection | None:
    """Build one consistent snapshot for the supported characteristic types.

    Both projections use the same currently applicable effect IDs. If either
    side is incomplete or ambiguous, the combined result is UNKNOWN (None).
    """
    try:
        applicable = applicable_static_effect_ids(
            effects, element, source_zones=source_zones
        )
    except ValueError:
        return None
    power = project_power(
        base_power=base_power,
        applicable_effect_ids=applicable,
        modifiers=power_modifiers,
    )
    abilities = project_abilities(
        base_ability_ids=base_ability_ids,
        applicable_effect_ids=applicable,
        modifiers=ability_modifiers,
    )
    if power is None or abilities is None:
        return None
    return StaticCharacteristicProjection(
        element_instance_id=element.instance_id,
        power=power,
        abilities=abilities,
        applied_effect_ids=applicable,
    )


def project_card_face_characteristics(
    *,
    definition: CardDefinition,
    face_id: str,
    instance_id: str,
    zone_id: str,
    effects: tuple[StaticContinuousEffect, ...],
    source_zones: dict[str, str],
    power_modifiers: tuple[PowerModifier, ...],
    ability_modifiers: tuple[AbilityModifier, ...],
) -> StaticCharacteristicProjection | None:
    """Project a selected printed face without splitting the physical card.

    The face must be explicitly selected. This is especially important for
    Twin-Pact cards: both faces remain in one CardDefinition, while this
    projection uses only the chosen face's printed characteristics/abilities.
    """
    if definition.validate():
        return None
    matches = tuple(face for face in definition.faces if face.face_id == face_id)
    if len(matches) != 1:
        return None
    face = matches[0]
    element = ElementCharacteristics(
        instance_id=instance_id,
        zone_id=zone_id,
        civilizations=frozenset(face.civilizations),
        card_types=frozenset(face.card_types),
    )
    ability_ids = tuple(
        ability.ability_id
        for ability in definition.abilities
        if ability.source_face_id == face_id
    )
    if len(ability_ids) != len(set(ability_ids)):
        return None
    return project_static_characteristics(
        element=element,
        base_power=face.power,
        base_ability_ids=frozenset(ability_ids),
        effects=effects,
        source_zones=source_zones,
        power_modifiers=power_modifiers,
        ability_modifiers=ability_modifiers,
    )

"""Game-state data structures."""

from .state import AuraAttachment, CardComposition, CardInstance, CardLink, CastleFortification, CrossgearAttachment, WeaponAttachment, GameState, PlayerState, ZoneKind, ZoneState
from .card_definition import AbilityDefinition, AbilityKind, CardCatalog, CardDefinition, CardFaceDefinition
from .dimension_card_characteristics import (project_dimension_card_in_zone, project_dimension_card_name, project_dimension_spell_face, project_dimension_combined_face)
from .tamaseed_creature_characteristics import (BoardElementSnapshot, JashinTeioConditionResult, evaluate_jashin_teio_creature_condition, project_tamaseed_creature_characteristics, project_tamaseed_static_characteristics)
from .continuous_effects import CardIdentityOverlay, ShieldOriginLink, LeaveShieldReturnWatch
from .effect_state import ContinuousEffectState
from .continuous_effect_runtime import ContinuousEffectDuration, ContinuousEffectOrigin, ContinuousEffectRecord, snapshot_resolution_values
from .static_continuous_effects import (CharacteristicCheckTiming, ElementCharacteristics, StaticContinuousEffect, applicable_static_effect_ids, zone_entry_characteristics_are_ready, PowerModifier, PowerProjection, project_power, project_static_power, AbilityModifier, AbilityProjection, project_abilities, project_static_abilities, StaticCharacteristicProjection, project_static_characteristics, project_card_face_characteristics)
from .turn import TURN_STEP_ORDER, TurnCursor, TurnStep

__all__ = [
    "AuraAttachment", "CardComposition", "CardInstance", "CardLink", "CastleFortification", "CrossgearAttachment", "WeaponAttachment", "GameState", "PlayerState", "ZoneKind", "ZoneState",
    "AbilityDefinition", "AbilityKind", "CardCatalog", "CardDefinition", "CardFaceDefinition",
    "BoardElementSnapshot", "JashinTeioConditionResult", "evaluate_jashin_teio_creature_condition", "project_tamaseed_creature_characteristics", "project_tamaseed_static_characteristics",
    "project_dimension_card_in_zone", "project_dimension_card_name", "project_dimension_spell_face", "project_dimension_combined_face",
    "CardIdentityOverlay", "ShieldOriginLink", "LeaveShieldReturnWatch", "ContinuousEffectState",
    "ContinuousEffectDuration", "ContinuousEffectOrigin", "ContinuousEffectRecord", "snapshot_resolution_values",
    "CharacteristicCheckTiming", "ElementCharacteristics", "StaticContinuousEffect", "applicable_static_effect_ids", "zone_entry_characteristics_are_ready", "PowerModifier", "PowerProjection", "project_power", "project_static_power", "AbilityModifier", "AbilityProjection", "project_abilities", "project_static_abilities", "StaticCharacteristicProjection", "project_static_characteristics", "project_card_face_characteristics",
    "TURN_STEP_ORDER", "TurnCursor", "TurnStep",
]

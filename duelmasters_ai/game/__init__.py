"""Game-state data structures."""

from .state import CardInstance, GameState, PlayerState, ZoneState
from .card_definition import AbilityDefinition, AbilityKind, CardCatalog, CardDefinition, CardFaceDefinition
from .continuous_effects import CardIdentityOverlay, ShieldOriginLink, LeaveShieldReturnWatch
from .effect_state import ContinuousEffectState
from .continuous_effect_runtime import ContinuousEffectDuration, ContinuousEffectOrigin, ContinuousEffectRecord, snapshot_resolution_values
from .turn import TURN_STEP_ORDER, TurnCursor, TurnStep

__all__ = [
    "CardInstance", "GameState", "PlayerState", "ZoneState",
    "AbilityDefinition", "AbilityKind", "CardCatalog", "CardDefinition", "CardFaceDefinition",
    "CardIdentityOverlay", "ShieldOriginLink", "LeaveShieldReturnWatch", "ContinuousEffectState",
    "ContinuousEffectDuration", "ContinuousEffectOrigin", "ContinuousEffectRecord", "snapshot_resolution_values",
    "TURN_STEP_ORDER", "TurnCursor", "TurnStep",
]

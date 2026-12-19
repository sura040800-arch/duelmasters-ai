"""Lifecycle records for continuous effects under official rules 608.1-608.3.

The module models duration and resolution-time snapshots. It does not parse card
text, discover affected objects, or calculate layered characteristics.
"""
from dataclasses import dataclass
from enum import Enum


class ContinuousEffectOrigin(str, Enum):
    RESOLVED_ABILITY = "resolved_ability"
    STATIC_ABILITY = "static_ability"


class ContinuousEffectDuration(str, Enum):
    UNTIL_TURN_END = "until_turn_end"
    UNTIL_GAME_END = "until_game_end"
    SOURCE_IN_ZONE = "source_in_zone"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class ContinuousEffectRecord:
    effect_id: str
    origin: ContinuousEffectOrigin
    duration: ContinuousEffectDuration
    source_instance_id: str
    created_turn_id: str
    source_zone_id: str | None = None
    resolution_snapshot: tuple[tuple[str, int | str | bool], ...] = ()

    def validate(self) -> tuple[str, ...]:
        errors: list[str] = []
        for field in ("effect_id", "source_instance_id", "created_turn_id"):
            if not getattr(self, field).strip():
                errors.append(f"{field} は空にできません")
        if self.origin is ContinuousEffectOrigin.STATIC_ABILITY:
            if self.duration is not ContinuousEffectDuration.SOURCE_IN_ZONE:
                errors.append("常在型能力の継続的効果は SOURCE_IN_ZONE で管理します")
            if not self.source_zone_id or not self.source_zone_id.strip():
                errors.append("常在型能力には対応する source_zone_id が必要です")
        elif self.origin is ContinuousEffectOrigin.RESOLVED_ABILITY:
            if self.duration is ContinuousEffectDuration.SOURCE_IN_ZONE:
                errors.append("解決によって生成された効果に SOURCE_IN_ZONE は指定できません")
        keys = [key for key, _ in self.resolution_snapshot]
        if len(keys) != len(set(keys)):
            errors.append("resolution_snapshot のキーが重複しています")
        if any(not key.strip() for key in keys):
            errors.append("resolution_snapshot のキーは空にできません")
        return tuple(errors)

    def is_active(
        self,
        *,
        current_turn_id: str,
        source_current_zone_id: str | None = None,
        game_ended: bool = False,
    ) -> bool | None:
        """True/False when determinable; None when duration is not modeled."""
        if game_ended:
            return False
        if self.duration is ContinuousEffectDuration.UNKNOWN:
            return None
        if self.duration is ContinuousEffectDuration.UNTIL_GAME_END:
            return True
        if self.duration is ContinuousEffectDuration.UNTIL_TURN_END:
            return self.created_turn_id == current_turn_id
        if self.duration is ContinuousEffectDuration.SOURCE_IN_ZONE:
            return source_current_zone_id == self.source_zone_id
        return None


def snapshot_resolution_values(
    values: tuple[tuple[str, int | str | bool], ...],
) -> tuple[tuple[str, int | str | bool], ...]:
    """Freeze variable values at resolution time (608.2b)."""
    keys = [key for key, _ in values]
    if len(keys) != len(set(keys)):
        raise ValueError("解決時スナップショットのキーが重複しています")
    if any(not key.strip() for key in keys):
        raise ValueError("解決時スナップショットのキーは空にできません")
    return tuple(values)

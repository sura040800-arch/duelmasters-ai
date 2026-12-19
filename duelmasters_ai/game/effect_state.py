"""Indexed state for persistent card-identity effects.

The index exposes recorded overlays to rule evaluators. It does not decide when
an overlay starts/ends or whether a particular characteristic is affected.
"""
from dataclasses import dataclass

from .continuous_effects import CardIdentityOverlay


@dataclass(frozen=True)
class ContinuousEffectState:
    identity_overlays: tuple[CardIdentityOverlay, ...] = ()

    def validate(self, card_instance_ids: set[str], definition_ids: set[str]) -> tuple[str, ...]:
        errors: list[str] = []
        seen: set[str] = set()
        for overlay in self.identity_overlays:
            if overlay.affected_instance_id not in card_instance_ids:
                errors.append(f"identity overlay の対象カードが存在しません: {overlay.affected_instance_id}")
            if overlay.represented_definition_id not in definition_ids:
                errors.append(f"identity overlay の参照定義が存在しません: {overlay.represented_definition_id}")
            if overlay.affected_instance_id in seen:
                errors.append(f"同一カードに複数の identity overlay があります: {overlay.affected_instance_id}")
            seen.add(overlay.affected_instance_id)
        return tuple(errors)

    def represented_definition_id(self, instance_id: str, printed_definition_id: str) -> str:
        """Return recorded represented identity, otherwise printed identity.

        This is a data lookup only; it is not a full characteristic-layer
        calculation and must not be used as a legality decision.
        """
        matches = tuple(
            item for item in self.identity_overlays
            if item.affected_instance_id == instance_id
        )
        if len(matches) > 1:
            raise ValueError("同一カードに複数の identity overlay があります")
        return matches[0].represented_definition_id if matches else printed_definition_id

"""Persistent effect-state records.

These immutable records preserve relationships needed by effects that change a
card's effective identity while it is represented in another zone. They are
storage only: they do not apply replacement effects, generate triggers, or
decide zone movement. Those operations require separately verified rules.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class CardIdentityOverlay:
    """A card instance currently treated as another card's characteristics."""

    affected_instance_id: str
    represented_definition_id: str
    source_effect_id: str

    def __post_init__(self) -> None:
        for name in ("affected_instance_id", "represented_definition_id", "source_effect_id"):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} は空にできません")


@dataclass(frozen=True)
class ShieldOriginLink:
    """Links a face-up shield to the card/effect that created that shield."""

    shield_instance_id: str
    source_card_instance_id: str
    source_effect_id: str

    def __post_init__(self) -> None:
        for name in ("shield_instance_id", "source_card_instance_id", "source_effect_id"):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} は空にできません")


@dataclass(frozen=True)
class LeaveShieldReturnWatch:
    """Records a one-shot return condition tied to a specific shield instance.

    The watch is not itself a trigger and does not move a card. A rules module
    must establish that the linked shield actually left and determine the
    correct timing/interaction before resolving any return.
    """

    watched_shield_instance_id: str
    affected_card_instance_id: str
    source_effect_id: str
    consumed: bool = False

    def __post_init__(self) -> None:
        for name in ("watched_shield_instance_id", "affected_card_instance_id", "source_effect_id"):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} は空にできません")

    def consume(self) -> "LeaveShieldReturnWatch":
        """Return a consumed copy; callers must first verify the event."""
        if self.consumed:
            raise ValueError("この監視条件は既に消費されています")
        return LeaveShieldReturnWatch(
            self.watched_shield_instance_id,
            self.affected_card_instance_id,
            self.source_effect_id,
            consumed=True,
        )

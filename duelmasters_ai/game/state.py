"""Immutable, rules-neutral game-state structures.

These types store observations only. They do not decide whether a move is legal,
how an effect resolves, or what the official zone/step ordering is.
Those decisions belong to versioned, verified rules modules.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class CardInstance:
    instance_id: str
    card_definition_id: str
    owner_id: str
    tapped: bool = False


@dataclass(frozen=True)
class PlayerState:
    player_id: str


@dataclass(frozen=True)
class ZoneState:
    zone_id: str
    cards: tuple[CardInstance, ...] = ()
    owner_id: str | None = None


@dataclass(frozen=True)
class GameState:
    players: tuple[PlayerState, ...]
    zones: tuple[ZoneState, ...]
    active_player_id: str
    revision: int = 0

    def validate_structure(self) -> tuple[str, ...]:
        """Return structural errors; an empty tuple means structurally consistent.

        This is not a rules-legality check.
        """
        errors: list[str] = []
        player_ids = [player.player_id for player in self.players]
        if len(player_ids) != len(set(player_ids)):
            errors.append("player_id が重複しています")
        if self.active_player_id not in set(player_ids):
            errors.append("active_player_id が players に存在しません")

        zone_ids = [zone.zone_id for zone in self.zones]
        if len(zone_ids) != len(set(zone_ids)):
            errors.append("zone_id が重複しています")

        player_id_set = set(player_ids)
        seen_card_ids: set[str] = set()
        for zone in self.zones:
            if zone.owner_id is not None and zone.owner_id not in player_id_set:
                errors.append(f"ゾーン {zone.zone_id}: owner_id が不明です")
            for card in zone.cards:
                if card.instance_id in seen_card_ids:
                    errors.append(f"card instance_id が重複しています: {card.instance_id}")
                seen_card_ids.add(card.instance_id)
                if card.owner_id not in player_id_set:
                    errors.append(f"カード {card.instance_id}: owner_id が不明です")

        if self.revision < 0:
            errors.append("revision は 0 以上である必要があります")
        return tuple(errors)

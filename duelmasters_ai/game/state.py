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

        This is not a rules-legality check. Malformed nested values are reported
        rather than trusted or allowed to raise during validation.
        """
        errors: list[str] = []
        if not isinstance(self.players, tuple):
            errors.append("players は tuple である必要があります")
            players: tuple = ()
        else:
            players = self.players
        if not isinstance(self.zones, tuple):
            errors.append("zones は tuple である必要があります")
            zones: tuple = ()
        else:
            zones = self.zones

        player_ids: list[str] = []
        for player in players:
            if not isinstance(player, PlayerState):
                errors.append("players に不正な要素があります")
                continue
            if not isinstance(player.player_id, str) or not player.player_id.strip():
                errors.append("player_id が空または不正です")
                continue
            player_ids.append(player.player_id)
        if len(player_ids) != len(set(player_ids)):
            errors.append("player_id が重複しています")
        if not isinstance(self.active_player_id, str) or self.active_player_id not in set(player_ids):
            errors.append("active_player_id が players に存在しません")

        zone_ids: list[str] = []
        valid_zones: list[ZoneState] = []
        for zone in zones:
            if not isinstance(zone, ZoneState):
                errors.append("zones に不正な要素があります")
                continue
            if not isinstance(zone.zone_id, str) or not zone.zone_id.strip():
                errors.append("zone_id が空または不正です")
            else:
                zone_ids.append(zone.zone_id)
            if zone.owner_id is not None and (
                not isinstance(zone.owner_id, str) or zone.owner_id not in set(player_ids)
            ):
                errors.append(f"ゾーン {zone.zone_id}: owner_id が不明です")
            if not isinstance(zone.cards, tuple):
                errors.append(f"ゾーン {zone.zone_id}: cards は tuple である必要があります")
            else:
                valid_zones.append(zone)
        if len(zone_ids) != len(set(zone_ids)):
            errors.append("zone_id が重複しています")

        player_id_set = set(player_ids)
        seen_card_ids: set[str] = set()
        for zone in valid_zones:
            if not isinstance(zone.cards, tuple):
                continue
            for card in zone.cards:
                if not isinstance(card, CardInstance):
                    errors.append(f"ゾーン {zone.zone_id}: 不正なカード要素があります")
                    continue
                if not isinstance(card.instance_id, str) or not card.instance_id.strip():
                    errors.append("card instance_id が空または不正です")
                elif card.instance_id in seen_card_ids:
                    errors.append(f"card instance_id が重複しています: {card.instance_id}")
                else:
                    seen_card_ids.add(card.instance_id)
                if not isinstance(card.card_definition_id, str) or not card.card_definition_id.strip():
                    errors.append(f"カード {card.instance_id}: card_definition_id が空または不正です")
                if not isinstance(card.owner_id, str) or card.owner_id not in player_id_set:
                    errors.append(f"カード {card.instance_id}: owner_id が不明です")
                if not isinstance(card.tapped, bool):
                    errors.append(f"カード {card.instance_id}: tapped が bool ではありません")

        if isinstance(self.revision, bool) or not isinstance(self.revision, int) or self.revision < 0:
            errors.append("revision は 0 以上である必要があります")
            if not isinstance(self.revision, bool) and isinstance(self.revision, int) and self.revision >= 0:
                errors.pop()
                errors.append("revision は 0 以上の整数である必要があります")
        return tuple(errors)

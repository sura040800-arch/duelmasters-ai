"""Immutable, rules-neutral game-state structures.

These types store observations only. They do not decide whether a move is legal,
how an effect resolves, or what the official zone/step ordering is.
Those decisions belong to versioned, verified rules modules.
"""
from dataclasses import dataclass, field
from enum import Enum
from uuid import uuid4


@dataclass(frozen=True)
class CardInstance:
    instance_id: str
    card_definition_id: str
    owner_id: str
    tapped: bool = False
    physical_orientation: str = "vertical"
    current_face_id: str | None = None




@dataclass(frozen=True)
class AuraAttachment:
    """Observed attachment of one physical Aura card to a creature.

    order_index preserves the stacking order. It does not authorize the
    attachment or implement Aura movement/continuous effects.
    """
    aura_instance_id: str
    host_instance_id: str
    order_index: int


@dataclass(frozen=True)
class CastleFortification:
    """Observed Castle-to-shield fortification relationship (rule 304)."""
    castle_instance_id: str
    shield_instance_id: str


@dataclass(frozen=True)
class CrossgearAttachment:
    """Observed Crossgear-to-creature attachment (rules 303.3-303.5).

    Crossgear has its own phase and remains in the battle zone if its host
    leaves. This record stores the relationship; it does not authorize a
    cross action or verify its cost.
    """
    crossgear_instance_id: str
    host_instance_id: str


@dataclass(frozen=True)
class WeaponAttachment:
    """Observed Dragheart Weapon-to-creature attachment (rules 305.1-305.3)."""
    weapon_instance_id: str
    host_instance_id: str


@dataclass(frozen=True)
class CardLink:
    """Observed relationship between two physical cards in a composition.

    Positions and relation labels are stored facts only. This type does not
    decide whether a link is permitted or what it means under game rules.
    """
    source_instance_id: str
    target_instance_id: str
    relation: str
    source_position: str | None = None
    target_position: str | None = None


@dataclass(frozen=True)
class CardComposition:
    """Observed multi-card structure without inferred rules semantics.

    Examples of future structure kinds include evolution stacks, linked Gods,
    King Cell assemblies, and multi-card combined permanents. The engine must
    supply verified card-specific rules before interpreting any composition.
    """
    composition_id: str
    structure_kind: str
    component_instance_ids: tuple[str, ...]
    links: tuple[CardLink, ...] = ()
    effective_face_id: str | None = None
    controller_id: str | None = None


@dataclass(frozen=True)
class PlayerState:
    player_id: str


class TurnStep(str, Enum):
    """Major turn steps from Comprehensive Rules Ver.1.55, section 5."""

    TURN_START = "turn_start"
    DRAW = "draw"
    MANA_CHARGE = "mana_charge"
    MAIN = "main"
    ATTACK = "attack"
    TURN_END = "turn_end"


@dataclass(frozen=True)
class TurnContext:
    """Observed turn facts; this record does not itself authorize an action.

    mana_charges_used and mana_charge_limit may be None when the trusted
    event/effect ledger cannot establish them. In particular, rule 503.2
    allows continuous effects to change the normal one-card limit.
    """

    turn_number: int
    turn_player_id: str
    step: TurnStep
    mana_charges_used: int | None = None
    mana_charge_limit: int | None = None


class ZoneKind(str, Enum):
    """Official game-zone identity from Comprehensive Rules Ver.1.55, section 4."""

    DECK = "deck"
    HAND = "hand"
    BATTLE = "battle"
    GRAVEYARD = "graveyard"
    MANA = "mana"
    SHIELD = "shield"
    SUPER_DIMENSION = "super_dimension"
    SUPER_GR = "super_gr"
    ABYSS = "abyss"


@dataclass(frozen=True)
class ZoneState:
    zone_id: str
    cards: tuple[CardInstance, ...] = ()
    owner_id: str | None = None
    # None means the zone identity has not been verified; rules actions must
    # fail closed rather than infer it from zone_id.
    kind: ZoneKind | None = None


@dataclass(frozen=True)
class GameState:
    players: tuple[PlayerState, ...]
    zones: tuple[ZoneState, ...]
    active_player_id: str
    revision: int = 0
    compositions: tuple[CardComposition, ...] = ()
    aura_attachments: tuple[AuraAttachment, ...] = ()
    crossgear_attachments: tuple[CrossgearAttachment, ...] = ()
    castle_fortifications: tuple[CastleFortification, ...] = ()
    weapon_attachments: tuple[WeaponAttachment, ...] = ()
    # Stable identity for this game across immutable state revisions. Replay/import
    # callers must persist and restore this value rather than minting a new game.
    game_id: str = field(default_factory=lambda: uuid4().hex)
    # None means turn/step provenance has not been established; action evaluators must fail closed.
    turn_context: TurnContext | None = None

    def validate_structure(self) -> tuple[str, ...]:
        """Return structural errors; an empty tuple means structurally consistent.

        This is not a rules-legality check. Malformed nested values are reported
        rather than trusted or allowed to raise during validation.
        """
        errors: list[str] = []
        if not isinstance(self.game_id, str) or not self.game_id.strip():
            errors.append("game_id は空でない文字列である必要があります")
        if self.turn_context is not None:
            context = self.turn_context
            if not isinstance(context, TurnContext):
                errors.append("turn_context の型が不正です")
            else:
                if type(context.turn_number) is not int or context.turn_number < 1:
                    errors.append("turn_number は1以上の整数である必要があります")
                if not isinstance(context.turn_player_id, str) or not context.turn_player_id.strip():
                    errors.append("turn_player_id が空または不正です")
                if not isinstance(context.step, TurnStep):
                    errors.append("turn step が不正です")
                for name in ("mana_charges_used", "mana_charge_limit"):
                    value = getattr(context, name)
                    if value is not None and (type(value) is not int or value < 0):
                        errors.append(f"{name} は0以上の整数またはNoneである必要があります")
                if (context.mana_charges_used is not None
                        and context.mana_charge_limit is not None
                        and context.mana_charges_used > context.mana_charge_limit):
                    errors.append("mana_charges_used が mana_charge_limit を超えています")
                if (isinstance(context.turn_player_id, str)
                        and context.turn_player_id != self.active_player_id):
                    errors.append("turn_player_id と active_player_id が一致しません")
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
            if zone.kind is not None and not isinstance(zone.kind, ZoneKind):
                errors.append("zone kind が不正です。公式ゾーン種別を指定してください")
            if zone.owner_id is not None and (
                not isinstance(zone.owner_id, str) or zone.owner_id not in set(player_ids)
            ):
                errors.append("ゾーン owner_id が不明です")
            if not isinstance(zone.cards, tuple):
                errors.append("ゾーン cards は tuple である必要があります")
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
                    errors.append("ゾーンに不正なカード要素があります")
                    continue
                if not isinstance(card.instance_id, str) or not card.instance_id.strip():
                    errors.append("card instance_id が空または不正です")
                elif card.instance_id in seen_card_ids:
                    errors.append("card instance_id が重複しています")
                else:
                    seen_card_ids.add(card.instance_id)
                if not isinstance(card.card_definition_id, str) or not card.card_definition_id.strip():
                    errors.append("card_definition_id が空または不正です")
                if not isinstance(card.owner_id, str) or card.owner_id not in player_id_set:
                    errors.append("カード owner_id が不明です")
                if not isinstance(card.tapped, bool):
                    errors.append("tapped は bool である必要があります")
                if not isinstance(card.physical_orientation, str) or card.physical_orientation not in (
                    "vertical", "horizontal", "inverted"
                ):
                    errors.append("physical_orientation が不正です")
                if card.current_face_id is not None and (
                    not isinstance(card.current_face_id, str) or not card.current_face_id.strip()
                ):
                    errors.append("current_face_id が空または不正です")

        if not isinstance(self.aura_attachments, tuple):
            errors.append("aura_attachments は tuple である必要があります")
        else:
            attached_aura_ids: set[str] = set()
            attachment_positions: set[tuple[str, int]] = set()
            for attachment in self.aura_attachments:
                if not isinstance(attachment, AuraAttachment):
                    errors.append("aura_attachments に不正な要素があります")
                    continue
                aura_id = attachment.aura_instance_id
                host_id = attachment.host_instance_id
                if not isinstance(aura_id, str) or not aura_id.strip():
                    errors.append("aura_instance_id が空または不正です")
                elif aura_id not in seen_card_ids:
                    errors.append("存在しないオーラ物理カードです")
                elif aura_id in attached_aura_ids:
                    errors.append("同じオーラが複数回装着されています")
                else:
                    attached_aura_ids.add(aura_id)
                if not isinstance(host_id, str) or not host_id.strip():
                    errors.append("aura host_instance_id が空または不正です")
                elif host_id not in seen_card_ids:
                    errors.append("存在しないオーラ装着先です")
                if isinstance(aura_id, str) and isinstance(host_id, str) and aura_id == host_id:
                    errors.append("オーラ自身を装着先にはできません")
                if (isinstance(attachment.order_index, bool)
                        or not isinstance(attachment.order_index, int)
                        or attachment.order_index < 0):
                    errors.append("オーラの重なり順 order_index が不正です")
                elif isinstance(host_id, str):
                    position = (host_id, attachment.order_index)
                    if position in attachment_positions:
                        errors.append("同じ装着先でオーラの重なり順が重複しています")
                    attachment_positions.add(position)

        if not isinstance(self.castle_fortifications, tuple):
            errors.append("castle_fortifications は tuple である必要があります")
        else:
            fortified_castle_ids: set[str] = set()
            for relation in self.castle_fortifications:
                if not isinstance(relation, CastleFortification):
                    errors.append("castle_fortifications に不正な要素があります")
                    continue
                castle_id = relation.castle_instance_id
                shield_id = relation.shield_instance_id
                if not isinstance(castle_id, str) or not castle_id.strip():
                    errors.append("castle_instance_id が空または不正です")
                elif castle_id not in seen_card_ids:
                    errors.append("存在しない城の物理カードです")
                elif castle_id in fortified_castle_ids:
                    errors.append("同じ城が複数のシールドを要塞化しています")
                else:
                    fortified_castle_ids.add(castle_id)
                if not isinstance(shield_id, str) or not shield_id.strip():
                    errors.append("fortified shield_instance_id が空または不正です")
                elif shield_id not in seen_card_ids:
                    errors.append("存在しない要塞化先シールドです")
                if isinstance(castle_id, str) and isinstance(shield_id, str) and castle_id == shield_id:
                    errors.append("城自身を要塞化先にはできません")

        if not isinstance(self.crossgear_attachments, tuple):
            errors.append("crossgear_attachments は tuple である必要があります")
        else:
            attached_crossgear_ids: set[str] = set()
            for attachment in self.crossgear_attachments:
                if not isinstance(attachment, CrossgearAttachment):
                    errors.append("crossgear_attachments に不正な要素があります")
                    continue
                gear_id = attachment.crossgear_instance_id
                host_id = attachment.host_instance_id
                if not isinstance(gear_id, str) or not gear_id.strip():
                    errors.append("crossgear_instance_id が空または不正です")
                elif gear_id not in seen_card_ids:
                    errors.append("存在しないクロスギア物理カードです")
                elif gear_id in attached_crossgear_ids:
                    errors.append("同じクロスギアが複数のクリーチャーにクロスされています")
                else:
                    attached_crossgear_ids.add(gear_id)
                if not isinstance(host_id, str) or not host_id.strip():
                    errors.append("crossgear host_instance_id が空または不正です")
                elif host_id not in seen_card_ids:
                    errors.append("存在しないクロスギア装着先です")
                if isinstance(gear_id, str) and isinstance(host_id, str) and gear_id == host_id:
                    errors.append("クロスギア自身を装着先にはできません")

        if not isinstance(self.weapon_attachments, tuple):
            errors.append("weapon_attachments は tuple である必要があります")
        else:
            attached_weapon_ids: set[str] = set()
            for attachment in self.weapon_attachments:
                if not isinstance(attachment, WeaponAttachment):
                    errors.append("weapon_attachments に不正な要素があります")
                    continue
                weapon_id = attachment.weapon_instance_id
                host_id = attachment.host_instance_id
                if not isinstance(weapon_id, str) or not weapon_id.strip():
                    errors.append("weapon_instance_id が空または不正です")
                elif weapon_id not in seen_card_ids:
                    errors.append("存在しないウエポン物理カードです")
                elif weapon_id in attached_weapon_ids:
                    errors.append("同じウエポンが複数のクリーチャーに装備されています")
                else:
                    attached_weapon_ids.add(weapon_id)
                if not isinstance(host_id, str) or not host_id.strip():
                    errors.append("weapon host_instance_id が空または不正です")
                elif host_id not in seen_card_ids:
                    errors.append("存在しないウエポン装備先です")
                if isinstance(weapon_id, str) and isinstance(host_id, str) and weapon_id == host_id:
                    errors.append("ウエポン自身を装備先にはできません")

        composition_ids: set[str] = set()
        known_instance_ids = seen_card_ids
        if not isinstance(self.compositions, tuple):
            errors.append("compositions は tuple である必要があります")
        else:
            for composition in self.compositions:
                if not isinstance(composition, CardComposition):
                    errors.append("compositions に不正な要素があります")
                    continue
                if not isinstance(composition.composition_id, str) or not composition.composition_id.strip():
                    errors.append("composition_id が空または不正です")
                elif composition.composition_id in composition_ids:
                    errors.append("composition_id が重複しています")
                else:
                    composition_ids.add(composition.composition_id)
                if not isinstance(composition.structure_kind, str) or not composition.structure_kind.strip():
                    errors.append("composition structure_kind が空または不正です")
                if composition.controller_id is not None and (
                    not isinstance(composition.controller_id, str)
                    or composition.controller_id not in player_id_set
                ):
                    errors.append("composition controller_id が不明です")
                if not isinstance(composition.component_instance_ids, tuple):
                    errors.append("component_instance_ids は tuple である必要があります")
                    member_ids: set[str] = set()
                else:
                    member_ids = set()
                    for instance_id in composition.component_instance_ids:
                        if not isinstance(instance_id, str) or not instance_id.strip():
                            errors.append("component instance ID が空または不正です")
                        elif instance_id in member_ids:
                            errors.append("component instance ID が重複しています")
                        else:
                            member_ids.add(instance_id)
                        if isinstance(instance_id, str) and instance_id not in known_instance_ids:
                            errors.append("component instance ID が不明です（存在しない物理カード）")
                if not isinstance(composition.links, tuple):
                    errors.append("composition links は tuple である必要があります")
                    continue
                for link in composition.links:
                    if not isinstance(link, CardLink):
                        errors.append("composition link に不正な要素があります")
                        continue
                    endpoints_valid = (
                        isinstance(link.source_instance_id, str)
                        and isinstance(link.target_instance_id, str)
                    )
                    if not endpoints_valid:
                        errors.append("link endpoint が不正です")
                    elif link.source_instance_id not in member_ids or link.target_instance_id not in member_ids:
                        errors.append("link endpoint が構成カードに含まれていません")
                    elif link.source_instance_id == link.target_instance_id:
                        errors.append("link endpoint が同一カードを指しています")
                    if not isinstance(link.relation, str) or not link.relation.strip():
                        errors.append("link relation が空または不正です")
                    for position in (link.source_position, link.target_position):
                        if position is not None and (not isinstance(position, str) or not position.strip()):
                            errors.append("link position が空または不正です")

        if isinstance(self.revision, bool) or not isinstance(self.revision, int) or self.revision < 0:
            errors.append("revision は 0 以上である必要があります")
        return tuple(errors)

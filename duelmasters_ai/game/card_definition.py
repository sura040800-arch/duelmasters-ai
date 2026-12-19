"""Structured card definitions grounded in official card/ability terminology.

This module stores printed information. It deliberately does not interpret card text
or infer rules behavior from keywords.
"""
from dataclasses import dataclass
from enum import Enum


class AbilityKind(str, Enum):
    SPELL = "spell"
    TRIGGERED = "triggered"
    ACTIVATED = "activated"
    STATIC = "static"
    UNCLASSIFIED = "unclassified"


@dataclass(frozen=True)
class CardFaceDefinition:
    """One printed face/side of a physical card."""
    face_id: str
    name: str
    card_types: tuple[str, ...]
    civilizations: tuple[str, ...] = ()
    cost: int | None = None
    power: int | None = None
    tribes: tuple[str, ...] = ()
    printed_text: str = ""

    def validate(self) -> tuple[str, ...]:
        errors: list[str] = []
        if not self.face_id.strip():
            errors.append("face_id は空にできません")
        if not self.name.strip():
            errors.append("カード面の name は空にできません")
        if not self.card_types or any(not value.strip() for value in self.card_types):
            errors.append("card_types は空にできず、空文字を含められません")
        if len(self.card_types) != len(set(self.card_types)):
            errors.append("card_types が重複しています")
        if self.cost is not None and self.cost < 0:
            errors.append("cost は 0 以上である必要があります")
        return tuple(errors)


@dataclass(frozen=True)
class AbilityDefinition:
    ability_id: str
    source_face_id: str
    kind: AbilityKind
    printed_text: str
    paragraph_index: int | None = None

    def validate(self) -> tuple[str, ...]:
        errors: list[str] = []
        if not self.ability_id.strip():
            errors.append("ability_id は空にできません")
        if not self.source_face_id.strip():
            errors.append("source_face_id は空にできません")
        if not self.printed_text.strip():
            errors.append("printed_text は空にできません")
        if self.paragraph_index is not None and self.paragraph_index < 0:
            errors.append("paragraph_index は 0 以上である必要があります")
        return tuple(errors)


@dataclass(frozen=True)
class CardDefinition:
    """A physical card. Multiple faces remain one physical card definition."""
    card_definition_id: str
    faces: tuple[CardFaceDefinition, ...]
    abilities: tuple[AbilityDefinition, ...] = ()
    is_twin_pact: bool = False

    def validate(self) -> tuple[str, ...]:
        errors: list[str] = []
        if not self.card_definition_id.strip():
            errors.append("card_definition_id は空にできません")
        if not self.faces:
            errors.append("faces は最低 1 面必要です")
        face_ids = [face.face_id for face in self.faces]
        if len(face_ids) != len(set(face_ids)):
            errors.append("face_id が重複しています")
        for face in self.faces:
            errors.extend(face.validate())
        if self.is_twin_pact and len(self.faces) != 2:
            errors.append("ツインパクトは1枚のカード定義に2面を保持します")
        if not self.is_twin_pact and len(self.faces) > 1:
            errors.append("複数面カードは is_twin_pact 等の特別な構造を明示してください")
        for ability in self.abilities:
            errors.extend(ability.validate())
            if ability.source_face_id not in set(face_ids):
                errors.append(f"能力 {ability.ability_id}: source_face_id が存在しません")
        return tuple(errors)


@dataclass(frozen=True)
class CardCatalog:
    definitions: tuple[CardDefinition, ...]

    def validate_instances(self, instances) -> tuple[str, ...]:
        """Check references only; this is not a game-rules legality check."""
        errors: list[str] = []
        ids = [item.card_definition_id for item in self.definitions]
        if len(ids) != len(set(ids)):
            errors.append("card_definition_id が重複しています")
        known = set(ids)
        for definition in self.definitions:
            errors.extend(definition.validate())
        for instance in instances:
            if instance.card_definition_id not in known:
                errors.append(
                    f"カード {instance.instance_id}: card_definition_id がカタログにありません"
                )
        return tuple(errors)

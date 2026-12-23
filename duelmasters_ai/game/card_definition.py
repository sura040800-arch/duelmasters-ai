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
        if not isinstance(self.face_id, str) or not self.face_id.strip():
            errors.append("face_id は空でない文字列である必要があります")
        if not isinstance(self.name, str) or not self.name.strip():
            errors.append("カード面の name は空でない文字列である必要があります")
        if not isinstance(self.card_types, tuple) or not self.card_types or any(
            not isinstance(value, str) or not value.strip() for value in self.card_types
        ):
            errors.append("card_types は空でない文字列の tuple である必要があります")
        elif len(self.card_types) != len(set(self.card_types)):
            errors.append("card_types が重複しています")
        for field_name, values in (("civilizations", self.civilizations), ("tribes", self.tribes)):
            if not isinstance(values, tuple) or any(
                not isinstance(value, str) or not value.strip() for value in values
            ):
                errors.append(f"{field_name} は空でない文字列の tuple である必要があります")
        if self.cost is not None and (not isinstance(self.cost, int) or isinstance(self.cost, bool) or self.cost < 0):
            errors.append("cost は 0 以上の整数である必要があります")
        if self.power is not None and (not isinstance(self.power, int) or isinstance(self.power, bool)):
            errors.append("power は整数である必要があります")
        if not isinstance(self.printed_text, str):
            errors.append("printed_text は文字列である必要があります")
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
        if not isinstance(self.ability_id, str) or not self.ability_id.strip():
            errors.append("ability_id は空でない文字列である必要があります")
        if not isinstance(self.source_face_id, str) or not self.source_face_id.strip():
            errors.append("source_face_id は空でない文字列である必要があります")
        if not isinstance(self.kind, AbilityKind):
            errors.append("kind は AbilityKind である必要があります")
        if not isinstance(self.printed_text, str) or not self.printed_text.strip():
            errors.append("printed_text は空でない文字列である必要があります")
        if self.paragraph_index is not None and (
            not isinstance(self.paragraph_index, int) or isinstance(self.paragraph_index, bool)
            or self.paragraph_index < 0
        ):
            errors.append("paragraph_index は 0 以上の整数である必要があります")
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
        if not isinstance(self.card_definition_id, str) or not self.card_definition_id.strip():
            errors.append("card_definition_id は空でない文字列である必要があります")
        if not isinstance(self.faces, tuple) or not self.faces:
            errors.append("faces は最低 1 面の tuple である必要があります")
            face_ids: list[str] = []
        else:
            face_ids = []
            for face in self.faces:
                if not isinstance(face, CardFaceDefinition):
                    errors.append("faces には CardFaceDefinition のみ指定できます")
                    continue
                if isinstance(face.face_id, str):
                    face_ids.append(face.face_id)
                errors.extend(face.validate())
            if len(face_ids) != len(set(face_ids)):
                errors.append("face_id が重複しています")
        if not isinstance(self.is_twin_pact, bool):
            errors.append("is_twin_pact は bool である必要があります")
        elif self.is_twin_pact and isinstance(self.faces, tuple) and len(self.faces) != 2:
            errors.append("ツインパクトは1枚のカード定義に2面を保持します")
        if not isinstance(self.abilities, tuple):
            errors.append("abilities は tuple である必要があります")
        else:
            ability_ids: list[str] = []
            for ability in self.abilities:
                if not isinstance(ability, AbilityDefinition):
                    errors.append("abilities には AbilityDefinition のみ指定できます")
                    continue
                errors.extend(ability.validate())
                if isinstance(ability.ability_id, str) and ability.ability_id.strip():
                    ability_ids.append(ability.ability_id)
                if isinstance(ability.source_face_id, str) and ability.source_face_id not in set(face_ids):
                    errors.append(f"能力 {ability.ability_id}: source_face_id が存在しません")
                elif (
                    isinstance(ability.source_face_id, str)
                    and isinstance(ability.paragraph_index, int)
                    and not isinstance(ability.paragraph_index, bool)
                    and ability.paragraph_index >= 0
                ):
                    source_face = next(
                        (
                            face for face in self.faces
                            if isinstance(face, CardFaceDefinition)
                            and face.face_id == ability.source_face_id
                        ),
                        None,
                    )
                    if source_face is not None and isinstance(source_face.printed_text, str):
                        source_lines = source_face.printed_text.splitlines()
                        if ability.paragraph_index >= len(source_lines):
                            errors.append(
                                f"能力 {ability.ability_id}: paragraph_index が印刷テキストの範囲外です"
                            )
                        elif source_lines[ability.paragraph_index] != ability.printed_text:
                            errors.append(
                                f"能力 {ability.ability_id}: printed_text がカード原文と一致しません"
                            )
            if len(ability_ids) != len(set(ability_ids)):
                errors.append("ability_id が重複しています")
        return tuple(errors)


@dataclass(frozen=True)
class CardCatalog:
    definitions: tuple[CardDefinition, ...]

    def validate_instances(self, instances) -> tuple[str, ...]:
        """Check catalog references and input shape; this is not a legality check."""
        from duelmasters_ai.game.state import CardInstance

        errors: list[str] = []
        if not isinstance(self.definitions, tuple):
            errors.append("definitions は tuple である必要があります")
            definitions: tuple = ()
        else:
            definitions = self.definitions

        definition_ids: list[str] = []
        known_faces_by_definition: dict[str, set[str]] = {}
        for definition in definitions:
            if not isinstance(definition, CardDefinition):
                errors.append("definitions に CardDefinition 以外の要素があります")
                continue
            errors.extend(definition.validate())
            if isinstance(definition.card_definition_id, str) and definition.card_definition_id.strip():
                definition_ids.append(definition.card_definition_id)
                face_ids = known_faces_by_definition.setdefault(
                    definition.card_definition_id, set()
                )
                if isinstance(definition.faces, tuple):
                    face_ids.update(
                        face.face_id
                        for face in definition.faces
                        if isinstance(face, CardFaceDefinition)
                        and isinstance(face.face_id, str)
                        and face.face_id.strip()
                    )
        if len(definition_ids) != len(set(definition_ids)):
            errors.append("card_definition_id が重複しています")
        known = set(definition_ids)

        try:
            iterator = iter(instances)
        except Exception:
            errors.append("instances は正常に反復できる iterable である必要があります")
            return tuple(errors)

        seen_instance_ids: set[str] = set()
        index = 0
        while True:
            try:
                instance = next(iterator)
            except StopIteration:
                break
            except Exception:
                errors.append(f"instances[{index}] の読み取り中にエラーが発生しました")
                break

            if not isinstance(instance, CardInstance):
                errors.append(f"instances[{index}] は CardInstance ではありません")
                index += 1
                continue
            if not isinstance(instance.instance_id, str) or not instance.instance_id.strip():
                errors.append(f"instances[{index}]: instance_id が空または不正です")
            elif instance.instance_id in seen_instance_ids:
                errors.append(f"instance_id が重複しています: {instance.instance_id}")
            else:
                seen_instance_ids.add(instance.instance_id)
            if not isinstance(instance.owner_id, str) or not instance.owner_id.strip():
                errors.append(f"instances[{index}]: owner_id が空または不正です")
            if not isinstance(instance.card_definition_id, str) or not instance.card_definition_id.strip():
                errors.append(f"instances[{index}]: card_definition_id が空または不正です")
            elif instance.card_definition_id not in known:
                errors.append(
                    f"instances[{index}]: card_definition_id がカタログにありません"
                )
            elif instance.current_face_id is not None:
                if (
                    not isinstance(instance.current_face_id, str)
                    or not instance.current_face_id.strip()
                ):
                    errors.append(f"instances[{index}]: current_face_id が空または不正です")
                elif instance.current_face_id not in known_faces_by_definition.get(
                    instance.card_definition_id, set()
                ):
                    errors.append(
                        f"instances[{index}]: current_face_id がカード定義にありません"
                    )
            index += 1
        return tuple(errors)

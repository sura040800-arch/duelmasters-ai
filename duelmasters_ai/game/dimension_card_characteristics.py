"""Dimension Card characteristic views grounded in Ver.1.55 823 and official Q&A 49932-49933.

These projections expose card types, civilizations, and the officially defined standalone card name. They do not
authorize execution, infer costs/names/tribes, pay mana, or assemble cards.
"""
from .card_definition import CardFaceDefinition
from .static_continuous_effects import ElementCharacteristics

SOURCE_RULES = "総合ゲームルール Ver.1.55 823.1a-823.2a"
SOURCE_QA = "公式Q&A 49932・49933: https://dm.takaratomy.co.jp/rule/qa/49932/ ; https://dm.takaratomy.co.jp/rule/qa/49933/"

DIMENSION_SPELL = "ディメンジョン呪文"
DIMENSION_CELL = "ディメンジョン・セル"


def _valid_identity(instance_id: str, zone_id: str) -> bool:
    return (
        isinstance(instance_id, str) and bool(instance_id.strip())
        and isinstance(zone_id, str) and bool(zone_id.strip())
    )


def _valid_face(face: CardFaceDefinition) -> bool:
    try:
        return (
            isinstance(face, CardFaceDefinition)
            and isinstance(face.card_types, tuple)
            and all(isinstance(x, str) and x.strip() for x in face.card_types)
            and isinstance(face.civilizations, tuple)
            and all(isinstance(x, str) and x.strip() for x in face.civilizations)
            and not face.validate()
        )
    except (AttributeError, TypeError, ValueError):
        return False


def _projection(
    instance_id: str,
    zone_id: str,
    *,
    card_types: tuple[str, ...],
    civilizations: tuple[str, ...],
) -> ElementCharacteristics | None:
    if not _valid_identity(instance_id, zone_id):
        return None
    if not card_types or any(not isinstance(x, str) or not x.strip() for x in card_types):
        return None
    if any(not isinstance(x, str) or not x.strip() for x in civilizations):
        return None
    return ElementCharacteristics(
        instance_id=instance_id,
        zone_id=zone_id,
        civilizations=frozenset(civilizations),
        card_types=frozenset(card_types),
    )


def project_dimension_card_in_zone(
    instance_id: str,
    zone_id: str,
    *,
    spell_face: CardFaceDefinition,
    cell_face: CardFaceDefinition,
) -> ElementCharacteristics | None:
    """Q&A 49932: as a card in a zone, expose both spell and cell characteristics.

    The official Q&A explicitly confirms that a Dimension Card in the graveyard
    counts as a spell and has the cell-side civilization too (e.g. Fire).
    Only types/civilizations are projected here; ambiguous characteristics such
    as cost, name, and tribes are deliberately not guessed.
    """
    if not _valid_face(spell_face) or not _valid_face(cell_face):
        return None
    if spell_face.face_id == cell_face.face_id:
        return None
    if DIMENSION_SPELL not in spell_face.card_types or DIMENSION_CELL not in cell_face.card_types:
        return None
    return _projection(
        instance_id,
        zone_id,
        card_types=tuple(dict.fromkeys(spell_face.card_types + cell_face.card_types)),
        civilizations=tuple(dict.fromkeys(spell_face.civilizations + cell_face.civilizations)),
    )


def project_dimension_card_name(
    *,
    spell_face: CardFaceDefinition,
    cell_face: CardFaceDefinition,
) -> str | None:
    """Q&A 49933: a standalone Dimension Card is named by its Spell side only."""
    if not _valid_face(spell_face) or not _valid_face(cell_face):
        return None
    if DIMENSION_SPELL not in spell_face.card_types or DIMENSION_CELL not in cell_face.card_types:
        return None
    if spell_face.face_id == cell_face.face_id:
        return None
    return spell_face.name


def project_dimension_spell_face(
    instance_id: str,
    zone_id: str,
    *,
    spell_face: CardFaceDefinition,
) -> ElementCharacteristics | None:
    """823.1a: when treated as the Dimension Spell, use spell-face traits only."""
    if not _valid_face(spell_face) or DIMENSION_SPELL not in spell_face.card_types:
        return None
    return _projection(
        instance_id, zone_id,
        card_types=spell_face.card_types,
        civilizations=spell_face.civilizations,
    )


def project_dimension_combined_face(
    instance_id: str,
    zone_id: str,
    *,
    combined_face: CardFaceDefinition,
) -> ElementCharacteristics | None:
    """823.2a: the assembled card has only the combined face's characteristics."""
    if not _valid_face(combined_face):
        return None
    return _projection(
        instance_id, zone_id,
        card_types=combined_face.card_types,
        civilizations=combined_face.civilizations,
    )

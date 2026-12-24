"""Dimension Card characteristic views grounded in Ver.1.55 823 and official Q&A 49932-49933.

These public helpers currently fail closed. CardFaceDefinition validates only
shape; it does not prove that a face came from an authoritative Takara Tomy
card record or bind both faces to one physical card. Until that provenance
boundary exists, marker-only synthetic faces must not drive game characteristics.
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
    """Q&A 49932 facts are known, but supplied face identity is not trusted."""
    return None


def project_dimension_card_name(
    *,
    spell_face: CardFaceDefinition,
    cell_face: CardFaceDefinition,
) -> str | None:
    """Q&A 49933 names the Spell side; identity provenance is still required."""
    return None


def project_dimension_spell_face(
    instance_id: str,
    zone_id: str,
    *,
    spell_face: CardFaceDefinition,
) -> ElementCharacteristics | None:
    """823.1a projection awaits trusted official face provenance."""
    return None


def project_dimension_combined_face(
    instance_id: str,
    zone_id: str,
    *,
    combined_face: CardFaceDefinition,
) -> ElementCharacteristics | None:
    """823.2a projection awaits trusted official combined-face provenance."""
    return None

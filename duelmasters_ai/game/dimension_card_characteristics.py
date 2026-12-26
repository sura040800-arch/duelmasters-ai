"""Runtime-bound Dimension Card characteristic projections.

Caller-created faces are never sufficient authority. These projections require
the live-fetch RuntimeDimensionCardCatalog and retrieve exact reviewed faces
from that catalog before applying rules 823.1a-823.2a and Q&A 49932-49933.
"""
from .card_definition import CardFaceDefinition
from .static_continuous_effects import ElementCharacteristics

SOURCE_RULES = "総合ゲームルール Ver.1.55 823.1a-823.2a"
SOURCE_QA = "公式Q&A 49932・49933: https://dm.takaratomy.co.jp/rule/qa/49932/ ; https://dm.takaratomy.co.jp/rule/qa/49933/"

DIMENSION_SPELL = "ディメンジョン呪文"
DIMENSION_CELL = "ディメンジョン・セル"


def _verified_physical_faces(runtime_catalog, official_print_id):
    """Return exact physical faces only from a valid runtime catalog."""
    from ..rules.official_dimension_card_catalog import RuntimeDimensionCardCatalog

    if not isinstance(runtime_catalog, RuntimeDimensionCardCatalog):
        return None
    if not isinstance(official_print_id, str) or not official_print_id.strip():
        return None
    try:
        if runtime_catalog.validate_runtime_authority():
            return None
        faces = runtime_catalog.physical_faces(official_print_id)
    except (AttributeError, TypeError, ValueError):
        return None
    if not isinstance(faces, tuple) or len(faces) != 2:
        return None
    cell_face, spell_face = faces
    if not all(isinstance(face, CardFaceDefinition) and not face.validate()
               for face in faces):
        return None
    if (cell_face.face_id != f"{official_print_id}:cell"
            or cell_face.card_types != (DIMENSION_CELL,)):
        return None
    if (spell_face.face_id != f"{official_print_id}:spell"
            or spell_face.card_types != (DIMENSION_SPELL,)):
        return None
    return cell_face, spell_face


def project_verified_dimension_card_in_zone(
    instance_id: str,
    zone_id: str,
    *,
    runtime_catalog,
    official_print_id: str,
) -> ElementCharacteristics | None:
    """Q&A 49932: a physical card in a zone has both face types/civilizations."""
    if (not isinstance(instance_id, str) or not instance_id.strip()
            or not isinstance(zone_id, str) or not zone_id.strip()):
        return None
    faces = _verified_physical_faces(runtime_catalog, official_print_id)
    if faces is None:
        return None
    cell_face, spell_face = faces
    return ElementCharacteristics(
        instance_id=instance_id,
        zone_id=zone_id,
        civilizations=frozenset((*cell_face.civilizations, *spell_face.civilizations)),
        card_types=frozenset((*cell_face.card_types, *spell_face.card_types)),
    )


def project_verified_dimension_card_name(
    *,
    runtime_catalog,
    official_print_id: str,
) -> str | None:
    """Q&A 49933: name references use only the physical card's spell face."""
    faces = _verified_physical_faces(runtime_catalog, official_print_id)
    return faces[1].name if faces is not None else None


def project_verified_dimension_spell_face(
    instance_id: str,
    zone_id: str,
    *,
    runtime_catalog,
    official_print_id: str,
) -> ElementCharacteristics | None:
    """823.1a: while using the spell face, project only that face's characteristics."""
    if (not isinstance(instance_id, str) or not instance_id.strip()
            or not isinstance(zone_id, str) or not zone_id.strip()):
        return None
    faces = _verified_physical_faces(runtime_catalog, official_print_id)
    if faces is None:
        return None
    spell_face = faces[1]
    return ElementCharacteristics(
        instance_id=instance_id,
        zone_id=zone_id,
        civilizations=frozenset(spell_face.civilizations),
        card_types=frozenset(spell_face.card_types),
    )


def project_verified_dimension_combined_face(
    instance_id: str,
    zone_id: str,
    *,
    runtime_catalog,
    official_print_id: str,
) -> ElementCharacteristics | None:
    """823.2a: the combined virtual face replaces, rather than adds to, physical faces."""
    from ..rules.official_dimension_card_catalog import RuntimeDimensionCardCatalog

    if (not isinstance(runtime_catalog, RuntimeDimensionCardCatalog)
            or not isinstance(instance_id, str) or not instance_id.strip()
            or not isinstance(zone_id, str) or not zone_id.strip()
            or not isinstance(official_print_id, str) or not official_print_id.strip()):
        return None
    try:
        if runtime_catalog.validate_runtime_authority():
            return None
        face = runtime_catalog.combined_face(official_print_id)
    except (AttributeError, TypeError, ValueError):
        return None
    if (not isinstance(face, CardFaceDefinition) or face.validate()
            or face.face_id != f"{official_print_id}:combined-result"):
        return None
    return ElementCharacteristics(
        instance_id=instance_id,
        zone_id=zone_id,
        civilizations=frozenset(face.civilizations),
        card_types=frozenset(face.card_types),
    )


# Legacy untrusted-face entry points remain fail-closed. Callers must migrate
# to the runtime-bound functions above rather than supplying arbitrary faces.
def project_dimension_card_in_zone(
    instance_id: str,
    zone_id: str,
    *,
    spell_face: CardFaceDefinition,
    cell_face: CardFaceDefinition,
) -> ElementCharacteristics | None:
    """Untrusted caller-supplied faces cannot authorize Q&A 49932 projection."""
    return None


def project_dimension_card_name(
    *,
    spell_face: CardFaceDefinition,
    cell_face: CardFaceDefinition,
) -> str | None:
    """Untrusted caller-supplied faces cannot authorize Q&A 49933 projection."""
    return None


def project_dimension_spell_face(
    instance_id: str,
    zone_id: str,
    *,
    spell_face: CardFaceDefinition,
) -> ElementCharacteristics | None:
    """Untrusted caller-supplied faces cannot authorize 823.1a projection."""
    return None


def project_dimension_combined_face(
    instance_id: str,
    zone_id: str,
    *,
    combined_face: CardFaceDefinition,
) -> ElementCharacteristics | None:
    """Untrusted caller-supplied faces cannot authorize 823.2a projection."""
    return None

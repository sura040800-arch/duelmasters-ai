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



def project_dimension_card_instance_in_zone(
    game_state,
    instance_id: str,
    *,
    runtime_catalog,
    zone_id: str | None = None,
) -> ElementCharacteristics | None:
    """Resolve a live physical card instance to its exact official printing.

    The instance's card_definition_id must be the official print ID present in
    the runtime catalog. The instance must occur exactly once in a structurally
    valid GameState, and an optional requested zone must match its actual zone.
    No name-based or alternate-art guessing is performed.
    """
    from .state import GameState, CardInstance
    from ..rules.official_dimension_card_catalog import RuntimeDimensionCardCatalog

    if (not isinstance(game_state, GameState)
            or game_state.validate_structure()
            or not isinstance(runtime_catalog, RuntimeDimensionCardCatalog)
            or not isinstance(instance_id, str) or not instance_id.strip()
            or (zone_id is not None
                and (not isinstance(zone_id, str) or not zone_id.strip()))):
        return None
    try:
        if runtime_catalog.validate_runtime_authority():
            return None
        definitions = {
            definition.card_definition_id
            for definition in runtime_catalog.physical_catalog.definitions
            if getattr(definition, "card_definition_id", None)
        }
    except (AttributeError, TypeError, ValueError):
        return None

    matches = tuple(
        (zone, card)
        for zone in game_state.zones
        for card in zone.cards
        if isinstance(card, CardInstance) and card.instance_id == instance_id
    )
    if len(matches) != 1:
        return None
    actual_zone, card = matches[0]
    if zone_id is not None and actual_zone.zone_id != zone_id:
        return None
    # Official print IDs are exact catalog keys. Do not infer a printing from
    # the card name, set code fragments, or another printing's shared face.
    if card.card_definition_id not in definitions:
        return None
    return project_verified_dimension_card_in_zone(
        instance_id,
        actual_zone.zone_id,
        runtime_catalog=runtime_catalog,
        official_print_id=card.card_definition_id,
    )

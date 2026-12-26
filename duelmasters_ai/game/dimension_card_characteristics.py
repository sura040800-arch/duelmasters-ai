"""Fail-closed Dimension Card characteristic views.

The official rules and Q&A define the resulting characteristics, but the
runtime card model does not yet bind immutable official-source provenance to
the supplied faces. Structural markers alone must not affect game state.
"""
from .card_definition import CardFaceDefinition
from .static_continuous_effects import ElementCharacteristics

SOURCE_RULES = "総合ゲームルール Ver.1.55 823.1a-823.2a"
SOURCE_QA = "公式Q&A 49932・49933: https://dm.takaratomy.co.jp/rule/qa/49932/ ; https://dm.takaratomy.co.jp/rule/qa/49933/"

DIMENSION_SPELL = "ディメンジョン呪文"
DIMENSION_CELL = "ディメンジョン・セル"


def project_dimension_card_in_zone(
    instance_id: str,
    zone_id: str,
    *,
    spell_face: CardFaceDefinition,
    cell_face: CardFaceDefinition,
) -> ElementCharacteristics | None:
    """Q&A 49932 projection awaits verified physical-card provenance."""
    return None


def project_dimension_card_name(
    *,
    spell_face: CardFaceDefinition,
    cell_face: CardFaceDefinition,
) -> str | None:
    """Q&A 49933 projection awaits verified physical-card provenance."""
    return None


def project_dimension_spell_face(
    instance_id: str,
    zone_id: str,
    *,
    spell_face: CardFaceDefinition,
) -> ElementCharacteristics | None:
    """823.1a projection awaits verified official face provenance."""
    return None


def project_dimension_combined_face(
    instance_id: str,
    zone_id: str,
    *,
    combined_face: CardFaceDefinition,
) -> ElementCharacteristics | None:
    """823.2a projection awaits verified combined-face provenance."""
    return None

"""Narrow effect-target scopes for multi-card elements (Ver.1.55 rule 109.2a, 109.2c).

This module only projects *which physical card records* an already interpreted
effect addresses. It does not select legal targets, resolve effects, move cards,
or infer composition membership. Callers must provide a verified composition
and the subset of its components that are exposed as part of the element.
"""
from ..game.state import CardComposition


def selected_card_effect_targets(selected_instance_id: str) -> tuple[str, ...] | None:
    """109.2a: selecting a card directly addresses that physical card only."""
    if not isinstance(selected_instance_id, str) or not selected_instance_id.strip():
        return None
    return (selected_instance_id,)


def composition_element_effect_targets(
    composition: CardComposition,
    *,
    exposed_component_instance_ids: tuple[str, ...],
) -> tuple[str, ...] | None:
    """109.2c: an element-wide effect applies to all exposed component cards.

    The exposed subset is explicit input because attachments, seals, and other
    related cards are not automatically composition members. The function
    preserves the composition's physical component order and fails closed if
    the caller supplies duplicates, unknown members, or malformed data.
    """
    if not isinstance(composition, CardComposition):
        return None
    if not isinstance(composition.component_instance_ids, tuple):
        return None
    if not isinstance(exposed_component_instance_ids, tuple) or not exposed_component_instance_ids:
        return None
    if any(
        not isinstance(value, str) or not value.strip()
        for value in composition.component_instance_ids
    ):
        return None
    if any(
        not isinstance(value, str) or not value.strip()
        for value in exposed_component_instance_ids
    ):
        return None
    if len(composition.component_instance_ids) != len(set(composition.component_instance_ids)):
        return None
    if len(exposed_component_instance_ids) != len(set(exposed_component_instance_ids)):
        return None
    exposed = set(exposed_component_instance_ids)
    members = set(composition.component_instance_ids)
    if not exposed <= members:
        return None
    return tuple(
        instance_id
        for instance_id in composition.component_instance_ids
        if instance_id in exposed
    )

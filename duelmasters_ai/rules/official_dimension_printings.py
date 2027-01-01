""""Bounded ingestion of the reviewed official Dimension Card printing index.

This adapter exposes printed-face facts only. The checked-in index is a reviewed
source record, not a signature, live retrieval proof, rules evaluator, or
authorization token. Callers must not use these values to issue rule evidence.

Official basis: Takara Tomy Comprehensive Game Rules Ver.1.55, 823.1-823.2a.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Mapping
import json
import re

OFFICIAL_RULE_VERSION = "1.55"
OFFICIAL_RULE_PDF = "https://dm.takaratomy.co.jp/img/dm_rule_20261214.pdf"
_OFFICIAL_CARD_DETAIL = "https://dm.takaratomy.co.jp/card/detail/?id="
_OFFICIAL_DIMENSION_QA = "https://dm.takaratomy.co.jp/rule/qa/49932/"
_PRINT_ID = re.compile(r"dm26rp4-(?:SEC|SPR)\\d{3}\\Z")
_CIVILIZATIONS = frozenset({"光", "水", "闇", "火", "自然"})


class OfficialCardRecordError(ValueError):
    """The reviewed source record is incomplete or internally inconsistent."""


def _reject_duplicate_json_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject ambiguous JSON objects instead of silently keeping the last key."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise OfficialCardRecordError(f"duplicate JSON key in reviewed index: {key}")
        result[key] = value
    return result


@dataclass(frozen=True, slots=True)
class ReviewedDimensionPrinting:
    """Two printed faces belonging to one physical Dimension Card printing."""

    official_print_id: str
    card_name: str
    source_url: str
    cell_civilization: str
    spell_civilization: str
    spell_cost: int
    spell_abilities: tuple[str, ...]
    checked_date: str
    official_rules_version: str

    @property
    def authorization_eligible(self) -> bool:
        """A catalog snapshot never authorizes a live game action."""
        return False

    @property
    def whole_card_civilizations(self) -> tuple[str, ...]:
        """Return the physical card's card-as-card civilization set.

        The official Dimension FAQ 49932 explicitly says a physical Dimension
        Card has both Cell and Spell characteristics when treated as a card;
        its example is a dark/fire multicolor card that enters the mana zone
        tapped. This is distinct from a Cell-only or Spell-only execution and
        from the resulting combined creature under Ver.1.55 823.2a.
        """
        return tuple(dict.fromkeys((self.cell_civilization, self.spell_civilization)))


def _required_text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise OfficialCardRecordError(f"{field} must be a non-empty string")
    return value


def _required_iso_date(value: object, field: str) -> str:
    text = _required_text(value, field)
    try:
        parsed = date.fromisoformat(text)
    except ValueError as exc:
        raise OfficialCardRecordError(f"{field} must use YYYY-MM-DD") from exc
    if parsed.isoformat() != text:
        raise OfficialCardRecordError(f"{field} must use canonical YYYY-MM-DD")
    return text


def parse_reviewed_dimension_printing_index(
    document: Mapping[str, object],
) -> tuple[ReviewedDimensionPrinting, ...]:
    """Parse the reviewed two-face index without interpreting card effects.

    The parser checks provenance shape and physical-face identity only. It does
    not verify the remote page at runtime, authenticate the JSON, infer the
    resulting combined card, or establish action legality.
    """
    if not isinstance(document, Mapping):
        raise OfficialCardRecordError("document must be a mapping")
    if type(document.get("schema_version")) is not int or document["schema_version"] != 1:
        raise OfficialCardRecordError("unsupported schema_version")
    if document.get("record_kind") != "reviewed_official_dimension_card_printing_index":
        raise OfficialCardRecordError("unexpected record_kind")
    rules_version = _required_text(document.get("official_rules_version"), "official_rules_version")
    if rules_version != OFFICIAL_RULE_VERSION:
        raise OfficialCardRecordError("official rules version is not the supported Ver.1.55")
    checked_date = _required_iso_date(document.get("checked_date"), "checked_date")
    sources = document.get("official_sources")
    if (
        not isinstance(sources, list)
        or any(not isinstance(source, str) for source in sources)
        or OFFICIAL_RULE_PDF not in sources
        or _OFFICIAL_DIMENSION_QA not in sources
    ):
        raise OfficialCardRecordError(
            "official_sources must include the exact Ver.1.55 PDF and official Dimension FAQ 49932"
        )

    model = document.get("physical_card_model")
    if not isinstance(model, Mapping):
        raise OfficialCardRecordError("physical_card_model is missing")
    printings = model.get("printings")
    if not isinstance(printings, list) or not printings:
        raise OfficialCardRecordError("printings must be a non-empty list")

    parsed: list[ReviewedDimensionPrinting] = []
    seen_ids: set[str] = set()
    for index, raw in enumerate(printings):
        prefix = f"printings[{index}]"
        if not isinstance(raw, Mapping):
            raise OfficialCardRecordError(f"{prefix} must be a mapping")
        print_id = _required_text(raw.get("official_print_id"), f"{prefix}.official_print_id")
        if _PRINT_ID.fullmatch(print_id) is None or print_id in seen_ids:
            raise OfficialCardRecordError(f"{prefix}.official_print_id is invalid or duplicated")
        seen_ids.add(print_id)
        source_url = _required_text(raw.get("official_source_url"), f"{prefix}.official_source_url")
        if source_url != _OFFICIAL_CARD_DETAIL + print_id:
            raise OfficialCardRecordError(f"{prefix}.official_source_url does not match its print ID")
        card_name = _required_text(raw.get("card_name"), f"{prefix}.card_name")
        faces = raw.get("physical_faces")
        if not isinstance(faces, Mapping) or set(faces) != {"cell", "spell"}:
            raise OfficialCardRecordError(f"{prefix} must contain exactly cell and spell faces")
        cell, spell = faces["cell"], faces["spell"]
        if not isinstance(cell, Mapping) or not isinstance(spell, Mapping):
            raise OfficialCardRecordError(f"{prefix} face records must be mappings")
        if cell.get("card_type") != "ディメンジョン・セル":
            raise OfficialCardRecordError(f"{prefix}.cell is not a Dimension Cell")
        if spell.get("card_type") != "ディメンジョン呪文":
            raise OfficialCardRecordError(f"{prefix}.spell is not a Dimension Spell")
        cell_civ = _required_text(cell.get("civilization"), f"{prefix}.cell.civilization")
        spell_civ = _required_text(spell.get("civilization"), f"{prefix}.spell.civilization")
        if cell_civ not in _CIVILIZATIONS or spell_civ not in _CIVILIZATIONS:
            raise OfficialCardRecordError(f"{prefix} has an unknown civilization")
        cost = spell.get("cost")
        if type(cost) is not int or cost < 0:
            raise OfficialCardRecordError(f"{prefix}.spell.cost must be a non-negative integer")
        abilities = spell.get("abilities")
        if (
            not isinstance(abilities, list)
            or any(not isinstance(item, str) or not item.strip() for item in abilities)
        ):
            raise OfficialCardRecordError(f"{prefix}.spell.abilities must be non-empty text entries")
        parsed.append(ReviewedDimensionPrinting(
            official_print_id=print_id,
            card_name=card_name,
            source_url=source_url,
            cell_civilization=cell_civ,
            spell_civilization=spell_civ,
            spell_cost=cost,
            spell_abilities=tuple(abilities),
            checked_date=checked_date,
            official_rules_version=rules_version,
        ))
    return tuple(parsed)


def find_reviewed_dimension_printing(official_print_id: str) -> ReviewedDimensionPrinting | None:
    """Resolve an exact printing ID from the checked-in reviewed index.

    This avoids accepting caller-supplied card facts as the catalog source.
    The returned record remains descriptive only: it does not bind a live
    GameState CardInstance to this printing and never authorizes an action.
    None means the exact printing is not in the bounded reviewed index.
    """
    if not isinstance(official_print_id, str) or _PRINT_ID.fullmatch(official_print_id) is None:
        return None
    index_path = Path(__file__).resolve().parents[2] / "data" / "official_cards" / "dimension_card_quaon_gerdo.json"
    try:
        document = json.loads(
            index_path.read_text(encoding="utf-8"),
            object_pairs_hook=_reject_duplicate_json_keys,
        )
    except OfficialCardRecordError:
        raise
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise OfficialCardRecordError("reviewed official Dimension index is unavailable or malformed") from exc
    records = parse_reviewed_dimension_printing_index(document)
    return next((record for record in records if record.official_print_id == official_print_id), None)

"""Source-checked ingestion of reviewed official Dimension Card printings.

This builds data records from the two printed faces only. The combined result
shown on Takara Tomy's detail page is kept separate as a virtual game face.
The result is an auditable ingestion record, not a cryptographic credential or
permission to execute a game action.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..game.card_definition import CardDefinition, CardFaceDefinition
from .official_card_snapshot import (
    OfficialCardPageSnapshot,
    OfficialCardSourceError,
    fetch_official_card_snapshot,
    parse_official_card_page,
    verify_quaon_gerdo_printing_snapshot,
)

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INDEX = ROOT / "data" / "official_cards" / "dimension_card_quaon_gerdo.json"


@dataclass(frozen=True)
class OfficialDimensionCardIngestion:
    official_print_id: str
    source_url: str
    source_sha256: str
    physical_card: CardDefinition
    combined_result: CardFaceDefinition
    verification_errors: tuple[str, ...]

    def validate(self) -> tuple[str, ...]:
        errors = list(self.verification_errors)
        if not self.official_print_id or not self.source_sha256:
            errors.append("公式印刷IDまたは取得元ハッシュがありません")
        if self.physical_card.card_definition_id != self.official_print_id:
            errors.append("物理カード定義IDと公式印刷IDが一致しません")
        errors.extend(self.physical_card.validate())
        errors.extend(self.combined_result.validate())
        if len(self.physical_card.faces) != 2:
            errors.append("物理ディメンジョン・カードは2面である必要があります")
        return tuple(errors)


def load_reviewed_dimension_card_index(path: Path = DEFAULT_INDEX) -> dict[str, Any]:
    """Load the checked-in reviewed index; reject unknown schema or malformed rows."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise OfficialCardSourceError(f"公式カード照合インデックスを読めません: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise OfficialCardSourceError("公式カード照合インデックスのスキーマが未対応です")
    model = data.get("physical_card_model")
    if not isinstance(model, dict) or not isinstance(model.get("printings"), list):
        raise OfficialCardSourceError("公式カード印刷情報の一覧がありません")
    combined = model.get("combined_result")
    if not isinstance(combined, dict):
        raise OfficialCardSourceError("合体後カードの確認済み情報がありません")
    seen: set[str] = set()
    for row in model["printings"]:
        if not isinstance(row, dict):
            raise OfficialCardSourceError("印刷情報に不正なレコードがあります")
        card_id = row.get("official_print_id")
        if not isinstance(card_id, str) or not card_id or card_id in seen:
            raise OfficialCardSourceError("公式印刷IDが空または重複しています")
        seen.add(card_id)
    return data


def build_dimension_card_ingestion(
    snapshot: OfficialCardPageSnapshot,
    printing_record: dict[str, Any],
    combined_record: dict[str, Any],
) -> OfficialDimensionCardIngestion:
    """Compare a snapshot to a reviewed row, then construct two physical faces.

    The returned record preserves the source digest for audit. A snapshot can
    be manually constructed in Python, so this function alone is not an
    authenticity boundary and must not authorize gameplay.
    """
    errors = verify_quaon_gerdo_printing_snapshot(snapshot, printing_record, combined_record)
    if errors:
        raise OfficialCardSourceError("公式ページと確認済み印刷情報が不一致です: " + " / ".join(errors))
    sections = parse_official_card_page(snapshot)
    by_type = {section.field("type"): section for section in sections}
    cell = by_type["ディメンジョン・セル"]
    spell = by_type["ディメンジョン呪文"]
    cell_record = printing_record["physical_faces"]["cell"]
    spell_record = printing_record["physical_faces"]["spell"]
    print_id = printing_record["official_print_id"]

    cell_face = CardFaceDefinition(
        face_id=f"{print_id}:cell",
        # Display placeholder only; rule 823.1b says the Cell has no name.
        name="（セル面・ゲーム上の名前なし）",
        card_types=(cell.field("type"),),
        civilizations=(cell_record["civilization"],),
        cost=None,
        tribes=(),
        printed_text="",
    )
    spell_face = CardFaceDefinition(
        face_id=f"{print_id}:spell",
        name=printing_record["card_name"],
        card_types=(spell.field("type"),),
        civilizations=(spell_record["civilization"],),
        cost=int(spell_record["cost"]),
        tribes=(),
        printed_text="\n".join(spell.abilities),
    )
    physical = CardDefinition(
        card_definition_id=print_id,
        faces=(cell_face, spell_face),
        abilities=(),
        is_twin_pact=True,
    )
    combined_face = CardFaceDefinition(
        face_id=f"{print_id}:combined-result",
        name=combined_record["card_name"],
        card_types=(combined_record["card_type"],),
        civilizations=(combined_record["civilization"],),
        cost=int(combined_record["cost"]),
        power=int(combined_record["power"]),
        tribes=(),
        printed_text="\n".join(str(line) for line in combined_record["abilities"]),
    )
    result = OfficialDimensionCardIngestion(
        official_print_id=print_id,
        source_url=snapshot.final_url,
        source_sha256=snapshot.sha256,
        physical_card=physical,
        combined_result=combined_face,
        verification_errors=(),
    )
    result_errors = result.validate()
    if result_errors:
        raise OfficialCardSourceError("生成したカード定義の検証失敗: " + " / ".join(result_errors))
    return result


def fetch_dimension_card_ingestion(
    official_print_id: str,
    *,
    index_path: Path = DEFAULT_INDEX,
    timeout: float = 15.0,
) -> OfficialDimensionCardIngestion:
    """Fetch the exact official page and ingest only a reviewed print ID."""
    data = load_reviewed_dimension_card_index(index_path)
    model = data["physical_card_model"]
    rows = {row["official_print_id"]: row for row in model["printings"]}
    record = rows.get(official_print_id)
    if record is None:
        raise OfficialCardSourceError("未レビューの公式印刷IDは取り込めません")
    snapshot = fetch_official_card_snapshot(official_print_id, timeout=timeout)
    return build_dimension_card_ingestion(snapshot, record, model["combined_result"])



@dataclass(frozen=True)
class ReviewedDimensionCardCatalog:
    """One batch of source-checked physical printings plus separate virtual results.

    This is a data/catalog assembly convenience only. It does not carry
    cryptographic provenance and must not be used as gameplay authorization.
    """
    physical_catalog: object
    combined_results: tuple[CardFaceDefinition, ...]
    ingestions: tuple[OfficialDimensionCardIngestion, ...]

    def validate(self) -> tuple[str, ...]:
        from ..game.card_definition import CardCatalog

        errors: list[str] = []
        if not isinstance(self.physical_catalog, CardCatalog):
            errors.append("physical_catalog が CardCatalog ではありません")
        else:
            errors.extend(self.physical_catalog.validate_instances(()))
        if not isinstance(self.ingestions, tuple) or not self.ingestions:
            errors.append("取り込みレコードがありません")
            return tuple(errors)
        ids = [item.official_print_id for item in self.ingestions]
        if len(ids) != len(set(ids)):
            errors.append("公式印刷IDが重複しています")
        if len(self.combined_results) != len(self.ingestions):
            errors.append("合体後仮想面と取り込みレコードの件数が一致しません")
        physical_ids = {
            definition.card_definition_id
            for definition in self.physical_catalog.definitions
        } if isinstance(self.physical_catalog, CardCatalog) else set()
        if physical_ids != set(ids):
            errors.append("物理カードカタログと取り込みレコードのIDが一致しません")
        for item in self.ingestions:
            errors.extend(item.validate())
        if any(face in tuple(
            face for definition in self.physical_catalog.definitions
            for face in definition.faces
        ) for face in self.combined_results):
            errors.append("合体後仮想面が物理カードの2面に混入しています")
        return tuple(errors)


def build_reviewed_dimension_card_catalog(
    ingestions: tuple[OfficialDimensionCardIngestion, ...],
) -> ReviewedDimensionCardCatalog:
    """Assemble already source-checked records without granting runtime authority."""
    from ..game.card_definition import CardCatalog

    if not isinstance(ingestions, tuple) or not ingestions:
        raise OfficialCardSourceError("取り込みレコードは空でない tuple で指定してください")
    for item in ingestions:
        if not isinstance(item, OfficialDimensionCardIngestion):
            raise OfficialCardSourceError("未対応の取り込みレコードが含まれています")
        errors = item.validate()
        if errors:
            raise OfficialCardSourceError("取り込みレコードの検証失敗: " + " / ".join(errors))
    ids = [item.official_print_id for item in ingestions]
    if len(ids) != len(set(ids)):
        raise OfficialCardSourceError("公式印刷IDが重複しています")
    result = ReviewedDimensionCardCatalog(
        physical_catalog=CardCatalog(tuple(item.physical_card for item in ingestions)),
        combined_results=tuple(item.combined_result for item in ingestions),
        ingestions=ingestions,
    )
    errors = result.validate()
    if errors:
        raise OfficialCardSourceError("統合カタログの検証失敗: " + " / ".join(errors))
    return result


def fetch_reviewed_dimension_card_catalog(
    *,
    index_path: Path = DEFAULT_INDEX,
    timeout: float = 15.0,
) -> ReviewedDimensionCardCatalog:
    """Fetch and verify every printing listed in the reviewed official index.

    The operation is all-or-nothing: a missing, changed, or unverified page
    prevents construction of the batch catalog.
    """
    data = load_reviewed_dimension_card_index(index_path)
    model = data["physical_card_model"]
    ingestions = tuple(
        fetch_dimension_card_ingestion(
            row["official_print_id"], index_path=index_path, timeout=timeout
        )
        for row in model["printings"]
    )
    return build_reviewed_dimension_card_catalog(ingestions)



_RUNTIME_CATALOG_SEAL = object()


@dataclass(frozen=True)
class RuntimeDimensionCardCatalog:
    """In-process runtime binding created only by the live official fetch path.

    This is an application-level trust boundary, not a cryptographic security
    boundary. It prevents ordinary callers from promoting fixture-built or
    manually assembled ingestion records into runtime-authorized card data.
    """
    physical_catalog: object
    combined_results: tuple[CardFaceDefinition, ...]
    ingestions: tuple[OfficialDimensionCardIngestion, ...]
    _seal: object = field(default=None, repr=False, compare=False)

    def validate_runtime_authority(self) -> tuple[str, ...]:
        from ..game.card_definition import CardCatalog

        errors: list[str] = []
        if self._seal is not _RUNTIME_CATALOG_SEAL:
            errors.append("公式ページのライブ取得経路で作られた実行時バインドではありません")
        if not isinstance(self.physical_catalog, CardCatalog):
            errors.append("physical_catalog が CardCatalog ではありません")
        else:
            errors.extend(self.physical_catalog.validate_instances(()))
        if not isinstance(self.ingestions, tuple) or not self.ingestions:
            errors.append("取り込みレコードがありません")
            return tuple(errors)
        ids = [item.official_print_id for item in self.ingestions]
        if len(ids) != len(set(ids)):
            errors.append("公式印刷IDが重複しています")
        for item in self.ingestions:
            errors.extend(item.validate())
        if isinstance(self.physical_catalog, CardCatalog):
            definitions = {item.card_definition_id: item for item in self.physical_catalog.definitions}
            if set(definitions) != set(ids):
                errors.append("実行時物理カタログと公式取り込みレコードが一致しません")
            for item in self.ingestions:
                if definitions.get(item.official_print_id) != item.physical_card:
                    errors.append("物理カード定義が取り込みレコードと一致しません")
        if len(self.combined_results) != len(self.ingestions):
            errors.append("合体後仮想面と取り込みレコードの件数が一致しません")
        else:
            for item, face in zip(self.ingestions, self.combined_results):
                if face != item.combined_result:
                    errors.append("合体後仮想面が取り込みレコードと一致しません")
        return tuple(errors)

    def physical_faces(self, official_print_id: str) -> tuple[CardFaceDefinition, CardFaceDefinition] | None:
        """Return exact physical faces only while the runtime binding validates."""
        if self.validate_runtime_authority():
            return None
        for item in self.ingestions:
            if item.official_print_id == official_print_id:
                return item.physical_card.faces
        return None

    def combined_face(self, official_print_id: str) -> CardFaceDefinition | None:
        """Return the separate virtual combined face for a verified printing."""
        if self.validate_runtime_authority():
            return None
        for item in self.ingestions:
            if item.official_print_id == official_print_id:
                return item.combined_result
        return None


def fetch_runtime_dimension_card_catalog(
    *,
    index_path: Path = DEFAULT_INDEX,
    timeout: float = 15.0,
) -> RuntimeDimensionCardCatalog:
    """Create a runtime binding only after every reviewed official page is fetched.

    Fixture-built snapshots and the ordinary batch builder intentionally cannot
    mint this binding. The private seal is an in-process API guard, not a claim
    of cryptographic attestation or tamper-proof Python execution.
    """
    reviewed = fetch_reviewed_dimension_card_catalog(
        index_path=index_path, timeout=timeout
    )
    runtime = RuntimeDimensionCardCatalog(
        physical_catalog=reviewed.physical_catalog,
        combined_results=reviewed.combined_results,
        ingestions=reviewed.ingestions,
        _seal=_RUNTIME_CATALOG_SEAL,
    )
    errors = runtime.validate_runtime_authority()
    if errors:
        raise OfficialCardSourceError(
            "実行時カードカタログのバインド検証失敗: " + " / ".join(errors)
        )
    return runtime

"""Lossless ingestion of printed card text into reviewable instruction records.

No keywords are interpreted here. Every extracted paragraph remains
UNCLASSIFIED until a separately verified rule interpreter supports it.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from duelmasters_ai.game.card_definition import CardFaceDefinition
from duelmasters_ai.rules.status import DecisionStatus, RuleDecision

SOURCE = "カード面に収録された印刷テキスト（原文保持。ルール判定ではない）"


class TextRecordStatus(str, Enum):
    UNCLASSIFIED = "unclassified"


@dataclass(frozen=True)
class PrintedTextRecord:
    record_id: str
    face_id: str
    paragraph_index: int
    exact_text: str
    status: TextRecordStatus = TextRecordStatus.UNCLASSIFIED


@dataclass(frozen=True)
class PrintedTextIngestion:
    decision: RuleDecision
    records: tuple[PrintedTextRecord, ...]


def ingest_printed_text(face: CardFaceDefinition) -> PrintedTextIngestion:
    """Split only on physical line breaks; retain every nonblank line verbatim."""
    errors = face.validate()
    if errors:
        return PrintedTextIngestion(
            RuleDecision(DecisionStatus.UNKNOWN, "カード面の検証に失敗: " + " / ".join(errors), SOURCE),
            (),
        )
    if not face.printed_text:
        return PrintedTextIngestion(
            RuleDecision(DecisionStatus.UNKNOWN, "印刷テキストが登録されていません", SOURCE),
            (),
        )

    records: list[PrintedTextRecord] = []
    for line_index, line in enumerate(face.printed_text.splitlines()):
        if not line.strip():
            continue
        records.append(PrintedTextRecord(
            record_id=f"{face.face_id}:line:{line_index}",
            face_id=face.face_id,
            paragraph_index=line_index,
            exact_text=line,
        ))
    if not records:
        return PrintedTextIngestion(
            RuleDecision(DecisionStatus.UNKNOWN, "処理対象となる印刷テキストがありません", SOURCE),
            (),
        )
    return PrintedTextIngestion(
        RuleDecision(
            DecisionStatus.LEGAL,
            "印刷テキストを原文のまま行単位で取り込みました。各行は未分類で、効果実行には使用できません",
            SOURCE,
        ),
        tuple(records),
    )


def promote_verified_ability(
    record: PrintedTextRecord,
    *,
    official_kind: str,
    official_source_checked: bool,
    ability_id: str,
) -> tuple[RuleDecision, AbilityDefinition | None]:
    """Create a typed ability only after an explicit official-source check."""
    from duelmasters_ai.game.card_definition import AbilityDefinition, AbilityKind

    if not official_source_checked:
        return (
            RuleDecision(DecisionStatus.UNKNOWN, "公式カード情報・裁定の確認が未完了です", SOURCE),
            None,
        )
    if official_kind is AbilityKind.UNCLASSIFIED:
        return (
            RuleDecision(DecisionStatus.UNKNOWN, "未分類のままでは能力種別を確定できません", SOURCE),
            None,
        )
    if not ability_id.strip():
        return RuleDecision(DecisionStatus.UNKNOWN, "ability_id がありません", SOURCE), None
    ability = AbilityDefinition(
        ability_id=ability_id,
        source_face_id=record.face_id,
        kind=official_kind,
        printed_text=record.exact_text,
        paragraph_index=record.paragraph_index,
    )
    errors = ability.validate()
    if errors:
        return RuleDecision(DecisionStatus.UNKNOWN, "能力データ検証失敗: " + " / ".join(errors), SOURCE), None
    return RuleDecision(
        DecisionStatus.LEGAL,
        "公式情報の確認済み記録として能力を登録しました（効果の実行対応を意味しません）",
        SOURCE,
    ), ability

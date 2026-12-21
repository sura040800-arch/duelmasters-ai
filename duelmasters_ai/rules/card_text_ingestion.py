"""Lossless ingestion of printed card text into reviewable instruction records.

No keywords are interpreted here. Every extracted paragraph remains
UNCLASSIFIED until a separately verified rule interpreter supports it.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from duelmasters_ai.game.card_definition import AbilityDefinition, CardFaceDefinition
from duelmasters_ai.game.card_definition import AbilityKind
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

    def validate(self) -> tuple[str, ...]:
        errors: list[str] = []
        if not isinstance(self.record_id, str) or not self.record_id.strip():
            errors.append("record_id は空でない文字列である必要があります")
        if not isinstance(self.face_id, str) or not self.face_id.strip():
            errors.append("face_id は空でない文字列である必要があります")
        if (not isinstance(self.paragraph_index, int)
                or isinstance(self.paragraph_index, bool) or self.paragraph_index < 0):
            errors.append("paragraph_index は 0 以上の整数である必要があります")
        if not isinstance(self.exact_text, str) or not self.exact_text.strip():
            errors.append("exact_text は空でない文字列である必要があります")
        if self.status is not TextRecordStatus.UNCLASSIFIED:
            errors.append("未対応のテキストレコード状態です")
        return tuple(errors)


@dataclass(frozen=True)
class PrintedTextIngestion:
    decision: RuleDecision
    records: tuple[PrintedTextRecord, ...]


def ingest_printed_text(face: CardFaceDefinition) -> PrintedTextIngestion:
    """Split only on physical line breaks; retain every nonblank line verbatim."""
    from duelmasters_ai.game.card_definition import CardFaceDefinition as FaceType

    if not isinstance(face, FaceType):
        return PrintedTextIngestion(
            RuleDecision(DecisionStatus.UNKNOWN, "入力が CardFaceDefinition ではありません", SOURCE),
            (),
        )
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
    official_kind: AbilityKind,
    official_source_checked: bool,
    ability_id: str,
) -> tuple[RuleDecision, AbilityDefinition | None]:
    """Create a typed ability only after an explicit official-source check."""
    from duelmasters_ai.game.card_definition import AbilityDefinition, AbilityKind as Kind

    if not isinstance(record, PrintedTextRecord):
        return RuleDecision(DecisionStatus.UNKNOWN, "入力が PrintedTextRecord ではありません", SOURCE), None
    record_errors = record.validate()
    if record_errors:
        return RuleDecision(
            DecisionStatus.UNKNOWN, "印刷テキスト記録の検証失敗: " + " / ".join(record_errors), SOURCE
        ), None
    if not isinstance(official_source_checked, bool) or not official_source_checked:
        return (
            RuleDecision(DecisionStatus.UNKNOWN, "公式カード情報・裁定の確認が未完了です", SOURCE),
            None,
        )
    if not isinstance(official_kind, Kind) or official_kind is Kind.UNCLASSIFIED:
        return (
            RuleDecision(DecisionStatus.UNKNOWN, "公式情報に基づく能力種別が確定していません", SOURCE),
            None,
        )
    if not isinstance(ability_id, str) or not ability_id.strip():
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

"""Retrieve bounded, auditable snapshots of official Duel Masters card pages.

A snapshot records what the official host returned. Its digest detects accidental
or later mutation; it is NOT a signature, a ruling review, or proof against a
caller deliberately constructing a fake Python object. Game rules must not
promote abilities or authorize Dimension Card behavior from this object alone.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.request import Request, urlopen

OFFICIAL_CARD_HOST = "dm.takaratomy.co.jp"
OFFICIAL_CARD_PATH = "/card/detail/"
MAX_CARD_PAGE_BYTES = 2 * 1024 * 1024
_CARD_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,63}$")


class OfficialCardSourceError(ValueError):
    """The official card page could not be safely retrieved or validated."""


def official_card_page_url(card_id: str) -> str:
    if not isinstance(card_id, str) or not _CARD_ID_PATTERN.fullmatch(card_id):
        raise OfficialCardSourceError("公式カードIDの形式が不正です")
    return f"https://{OFFICIAL_CARD_HOST}{OFFICIAL_CARD_PATH}?id={card_id}"


@dataclass(frozen=True)
class OfficialCardPageSnapshot:
    card_id: str
    requested_url: str
    final_url: str
    fetched_at: str
    content_type: str
    html_bytes: bytes
    sha256: str

    def validate(self) -> tuple[str, ...]:
        errors: list[str] = []
        try:
            expected_url = official_card_page_url(self.card_id)
        except OfficialCardSourceError:
            expected_url = ""
            errors.append("card_id が不正です")
        if self.requested_url != expected_url:
            errors.append("requested_url が公式カード詳細URLと一致しません")
        if self.final_url != expected_url:
            errors.append("リダイレクト先が要求した公式カード詳細URLと一致しません")
        try:
            parsed_time = datetime.fromisoformat(self.fetched_at)
            if parsed_time.tzinfo is None:
                errors.append("fetched_at にタイムゾーンがありません")
        except (TypeError, ValueError):
            errors.append("fetched_at が ISO 8601 日時ではありません")
        if not isinstance(self.content_type, str) or self.content_type.split(";", 1)[0].strip().lower() != "text/html":
            errors.append("応答 Content-Type が text/html ではありません")
        if not isinstance(self.html_bytes, bytes) or not self.html_bytes:
            errors.append("HTML本文が空または bytes ではありません")
        elif len(self.html_bytes) > MAX_CARD_PAGE_BYTES:
            errors.append("HTML本文が許容サイズを超えています")
        if not isinstance(self.sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", self.sha256):
            errors.append("sha256 の形式が不正です")
        elif isinstance(self.html_bytes, bytes) and hashlib.sha256(self.html_bytes).hexdigest() != self.sha256:
            errors.append("HTML本文と sha256 が一致しません")
        return tuple(errors)


def fetch_official_card_snapshot(card_id: str, *, timeout: float = 15.0) -> OfficialCardPageSnapshot:
    """Fetch one exact official card detail URL and retain its raw response.

    Redirects to another URL, non-HTML responses, empty pages, and oversized
    bodies are rejected. Network errors are surfaced as OfficialCardSourceError.
    """
    url = official_card_page_url(card_id)
    if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or timeout <= 0:
        raise OfficialCardSourceError("timeout は正の数値である必要があります")
    request = Request(url, headers={
        "Accept": "text/html",
        "User-Agent": "DuelMastersAI-official-card-source/0.1",
    })
    try:
        with urlopen(request, timeout=timeout) as response:
            final_url = response.geturl()
            content_type = response.headers.get("Content-Type", "")
            html_bytes = response.read(MAX_CARD_PAGE_BYTES + 1)
    except Exception as exc:
        raise OfficialCardSourceError(f"公式カードページを取得できません: {exc}") from exc
    if final_url != url:
        raise OfficialCardSourceError("公式カードページ以外へのリダイレクトを拒否しました")
    if content_type.split(";", 1)[0].strip().lower() != "text/html":
        raise OfficialCardSourceError("応答 Content-Type が text/html ではありません")
    if not html_bytes:
        raise OfficialCardSourceError("公式カードページの本文が空です")
    if len(html_bytes) > MAX_CARD_PAGE_BYTES:
        raise OfficialCardSourceError("公式カードページが許容サイズを超えています")
    snapshot = OfficialCardPageSnapshot(
        card_id=card_id, requested_url=url, final_url=final_url,
        fetched_at=datetime.now(timezone.utc).isoformat(),
        content_type=content_type, html_bytes=html_bytes,
        sha256=hashlib.sha256(html_bytes).hexdigest(),
    )
    errors = snapshot.validate()
    if errors:
        raise OfficialCardSourceError("取得した公式カードページの検証失敗: " + " / ".join(errors))
    return snapshot


# The official detail page intentionally contains three separate card-itself
# blocks: the two physical faces and the resulting combined card. Parsing these
# blocks is source comparison only; it does not create runtime game authority.
_VOID_TAGS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
})
_CARD_FIELDS = (
    "type", "civil", "cost", "power", "race", "illusttxt",
    "skills", "flavor", "rarelity",
)


class _OfficialCardDetailHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.sections: list[dict[str, object]] = []
        self.current: dict[str, object] | None = None
        self.card_depth: int | None = None
        self.capture: str | None = None
        self.capture_depth: int | None = None
        self.buffer: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        attributes = dict(attrs)
        classes = set((attributes.get("class") or "").split())
        if tag == "div" and "card-itself" in classes:
            if self.current is not None:
                raise OfficialCardSourceError("card-itself ブロックが入れ子になっています")
            self.current = {"fields": {}, "heading": ""}
            self.sections.append(self.current)
            self.card_depth = len(self.stack) + 1

        if self.current is not None and self.capture is None:
            if tag in ("h1", "h2", "h3", "h4") and not self.current["heading"]:
                self.capture = "heading"
                self.capture_depth = len(self.stack) + 1
                self.buffer = []
            else:
                fields = self.current["fields"]
                for field in _CARD_FIELDS:
                    if field in classes:
                        if field in fields:
                            raise OfficialCardSourceError(f"公式カード欄 {field} が重複しています")
                        self.capture = field
                        self.capture_depth = len(self.stack) + 1
                        self.buffer = []
                        break
        elif self.current is not None and self.capture == "skills" and tag in ("li", "br"):
            if self.buffer and self.buffer[-1] != "\\n":
                self.buffer.append("\\n")

        if tag not in _VOID_TAGS:
            self.stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if (
            self.capture is not None
            and self.stack
            and len(self.stack) == self.capture_depth
            and self.stack[-1] == tag
        ):
            value = "".join(self.buffer).replace("\\xa0", " ").strip()
            if self.capture == "heading":
                self.current["heading"] = value
            else:
                self.current["fields"][self.capture] = value
            self.capture = None
            self.capture_depth = None
            self.buffer = []

        if self.current is not None and tag == "div" and len(self.stack) == self.card_depth:
            self.current = None
            self.card_depth = None

        if self.stack:
            if self.stack[-1] == tag:
                self.stack.pop()
            elif tag in self.stack:
                reverse_index = self.stack[::-1].index(tag)
                self.stack = self.stack[:len(self.stack) - 1 - reverse_index]

    def handle_data(self, data: str) -> None:
        if self.capture is not None:
            self.buffer.append(data)


@dataclass(frozen=True)
class OfficialCardPageSection:
    heading: str
    fields: tuple[tuple[str, str], ...]

    def field(self, name: str) -> str:
        return dict(self.fields).get(name, "")

    @property
    def abilities(self) -> tuple[str, ...]:
        return tuple(line.strip() for line in self.field("skills").splitlines() if line.strip())


def parse_official_card_page(snapshot: OfficialCardPageSnapshot) -> tuple[OfficialCardPageSection, ...]:
    """Parse the three visible card blocks from a validated official HTML snapshot.

    Expected shape is exactly one Cell, one Spell, and one combined-result
    block. The returned data is not a signature or runtime authorization token.
    """
    if not isinstance(snapshot, OfficialCardPageSnapshot):
        raise OfficialCardSourceError("公式カードページスナップショットではありません")
    errors = snapshot.validate()
    if errors:
        raise OfficialCardSourceError("スナップショット検証失敗: " + " / ".join(errors))
    try:
        html = snapshot.html_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise OfficialCardSourceError("公式カードHTMLがUTF-8ではありません") from exc

    parser = _OfficialCardDetailHTMLParser()
    try:
        parser.feed(html)
        parser.close()
    except OfficialCardSourceError:
        raise
    except Exception as exc:
        raise OfficialCardSourceError(f"公式カードHTMLを解析できません: {exc}") from exc
    if parser.current is not None or parser.capture is not None:
        raise OfficialCardSourceError("公式カードHTMLのブロックが閉じられていません")
    if len(parser.sections) != 3:
        raise OfficialCardSourceError(
            f"公式カード詳細ページのカード情報ブロック数が3ではありません: {len(parser.sections)}"
        )

    sections = []
    for raw in parser.sections:
        heading = raw.get("heading")
        fields = raw.get("fields")
        if not isinstance(heading, str) or not heading.strip() or not isinstance(fields, dict):
            raise OfficialCardSourceError("公式カード情報ブロックの見出しまたは項目がありません")
        if not fields.get("type") or not fields.get("civil"):
            raise OfficialCardSourceError("公式カード情報ブロックの種類または文明がありません")
        sections.append(OfficialCardPageSection(
            heading=heading,
            fields=tuple(sorted((str(key), str(value)) for key, value in fields.items())),
        ))

    expected_types = {
        "ディメンジョン・セル",
        "ディメンジョン呪文",
        "ディメンジョン・スーパー・クリーチャー",
    }
    actual_types = [section.field("type") for section in sections]
    if set(actual_types) != expected_types or len(set(actual_types)) != 3:
        raise OfficialCardSourceError("セル面・呪文面・合体結果の3種類を一意に特定できません")
    return tuple(sections)


def _normalize_official_rules_text(value: str) -> str:
    value = re.sub(r"\\s*\\[dd01\\]\\s*", "[dd01]", value)
    return " ".join(value.split())


def verify_quaon_gerdo_printing_snapshot(
    snapshot: OfficialCardPageSnapshot,
    printing_record: dict[str, object],
    combined_result: dict[str, object],
) -> tuple[str, ...]:
    """Compare a fetched official page against one reviewed physical-print record.

    This checks source transcription and the two-face/combined-result split. It
    deliberately does not classify abilities, authorize game actions, or
    establish cryptographic authenticity.
    """
    errors: list[str] = []
    try:
        sections = parse_official_card_page(snapshot)
    except OfficialCardSourceError as exc:
        return (str(exc),)

    card_id = printing_record.get("official_print_id")
    if snapshot.card_id != card_id:
        errors.append("スナップショットの公式カードIDと印刷レコードが一致しません")
    expected_url = printing_record.get("official_source_url")
    if snapshot.final_url != expected_url or snapshot.requested_url != expected_url:
        errors.append("取得URLと印刷レコードの公式URLが一致しません")

    by_type = {section.field("type"): section for section in sections}
    cell = by_type["ディメンジョン・セル"]
    spell = by_type["ディメンジョン呪文"]
    combined = by_type["ディメンジョン・スーパー・クリーチャー"]
    physical_name = printing_record.get("card_name")
    combined_name = combined_result.get("card_name")

    if cell.heading != spell.heading:
        errors.append("セル面と呪文面が同一物理カードの見出しに結び付いていません")
    physical_heading = cell.heading.split("(", 1)[0].strip()
    if physical_heading != f"{combined_name} / {physical_name}":
        errors.append("物理カード見出しの合体名・呪文名が登録内容と一致しません")
    combined_heading = combined.heading.split("(", 1)[0].strip()
    if combined_heading != combined_name:
        errors.append("合体後カードの見出しが登録内容と一致しません")

    print_id = str(card_id)
    if print_id.startswith("dm26rp4-SEC") and print_id[-3:].isdigit():
        expected_number = f"㊙{int(print_id[-3:])}/㊙24"
    elif print_id.startswith("dm26rp4-SPR") and print_id[-3:].isdigit():
        expected_number = f"SPR{int(print_id[-3:])}/SPR5"
    else:
        expected_number = ""
        errors.append("未対応の公式印刷ID形式です")
    if expected_number and expected_number != printing_record.get("official_page_catalog_number"):
        errors.append("登録された公式ページ収録番号が印刷IDと一致しません")
    if expected_number and expected_number not in cell.heading:
        errors.append("公式ページ見出しの収録番号が印刷IDと一致しません")
    if cell.field("rarelity") != printing_record.get("official_page_rarity_label"):
        errors.append("公式ページのレアリティ欄が登録された原文と一致しません")

    cell_record = printing_record.get("physical_faces", {}).get("cell", {})
    spell_record = printing_record.get("physical_faces", {}).get("spell", {})
    if cell.field("civil") != cell_record.get("civilization"):
        errors.append("セル面の文明が公式ページと一致しません")
    if any(cell.field(name) for name in ("cost", "power", "race", "skills")):
        errors.append("セル面に存在しないコスト・パワー・種族・能力欄が検出されました")
    if cell.field("illusttxt") != printing_record.get("illustrator"):
        errors.append("イラストレーター表記が公式ページと一致しません")

    if spell.field("civil") != spell_record.get("civilization"):
        errors.append("呪文面の文明が公式ページと一致しません")
    if spell.field("cost") != str(spell_record.get("cost")):
        errors.append("呪文面のコストが公式ページと一致しません")
    if list(spell.abilities) != spell_record.get("abilities"):
        errors.append("呪文面の能力原文が公式ページと一致しません")

    if combined.field("civil") != combined_result.get("civilization"):
        errors.append("合体後カードの文明が公式ページと一致しません")
    if combined.field("cost") != str(combined_result.get("cost")):
        errors.append("合体後カードのコストが公式ページと一致しません")
    if combined.field("power") != str(combined_result.get("power")):
        errors.append("合体後カードのパワーが公式ページと一致しません")
    if combined.field("race") != combined_result.get("tribe_display"):
        errors.append("合体後カードの種族表示が公式ページと一致しません")
    expected_combined_abilities = combined_result.get("abilities")
    if not isinstance(expected_combined_abilities, list):
        errors.append("合体後カードの能力原文リストが登録されていません")
    else:
        actual = [_normalize_official_rules_text(line) for line in combined.abilities]
        expected = [_normalize_official_rules_text(str(line)) for line in expected_combined_abilities]
        if actual != expected:
            errors.append("合体後カードの能力原文が公式ページと一致しません")
    if _normalize_official_rules_text(str(combined_result.get("source_text", ""))) != (
        _normalize_official_rules_text(combined.abilities[0]) if combined.abilities else ""
    ):
        errors.append("合体後カードの召喚条件原文が公式ページと一致しません")

    return tuple(errors)

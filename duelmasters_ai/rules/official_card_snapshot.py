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

import hashlib
import unittest
from datetime import datetime, timezone
from email.message import Message
from unittest.mock import patch

from duelmasters_ai.rules.official_card_snapshot import (
    MAX_CARD_PAGE_BYTES, OfficialCardPageSnapshot, OfficialCardSourceError,
    fetch_official_card_snapshot, official_card_page_url,
)


class FakeResponse:
    def __init__(self, body=b"<html>official</html>", url=None, content_type="text/html; charset=utf-8"):
        self.body = body
        self.url = url or official_card_page_url("dm26rp4-SPR002")
        self.headers = Message()
        self.headers["Content-Type"] = content_type
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def geturl(self): return self.url
    def read(self, size=-1): return self.body[:size]


class OfficialCardSnapshotTests(unittest.TestCase):
    def test_builds_only_canonical_official_card_urls(self):
        self.assertEqual(official_card_page_url("dm26rp4-SPR002"), "https://dm.takaratomy.co.jp/card/detail/?id=dm26rp4-SPR002")
        for invalid in ("", "../qa/1", "https://example.com", "a b", None):
            with self.subTest(invalid=invalid), self.assertRaises(OfficialCardSourceError):
                official_card_page_url(invalid)

    @patch("duelmasters_ai.rules.official_card_snapshot.urlopen")
    def test_fetches_and_hashes_exact_official_response(self, mocked_urlopen):
        body = b"<html><p>Dimension Cell</p></html>"
        mocked_urlopen.return_value = FakeResponse(body=body)
        snapshot = fetch_official_card_snapshot("dm26rp4-SPR002")
        self.assertEqual(snapshot.html_bytes, body)
        self.assertEqual(snapshot.sha256, hashlib.sha256(body).hexdigest())
        self.assertEqual(snapshot.final_url, snapshot.requested_url)
        self.assertEqual(snapshot.validate(), ())
        mocked_urlopen.assert_called_once()

    @patch("duelmasters_ai.rules.official_card_snapshot.urlopen")
    def test_rejects_redirect_to_noncanonical_url(self, mocked_urlopen):
        mocked_urlopen.return_value = FakeResponse(url="https://example.com/card")
        with self.assertRaises(OfficialCardSourceError):
            fetch_official_card_snapshot("dm26rp4-SPR002")

    @patch("duelmasters_ai.rules.official_card_snapshot.urlopen")
    def test_rejects_non_html_empty_and_oversized_responses(self, mocked_urlopen):
        mocked_urlopen.return_value = FakeResponse(content_type="application/json")
        with self.assertRaises(OfficialCardSourceError): fetch_official_card_snapshot("dm26rp4-SPR002")
        mocked_urlopen.return_value = FakeResponse(body=b"")
        with self.assertRaises(OfficialCardSourceError): fetch_official_card_snapshot("dm26rp4-SPR002")
        mocked_urlopen.return_value = FakeResponse(body=b"x" * (MAX_CARD_PAGE_BYTES + 1))
        with self.assertRaises(OfficialCardSourceError): fetch_official_card_snapshot("dm26rp4-SPR002")

    def test_snapshot_validation_detects_tampered_body(self):
        body = b"<html>official</html>"
        snapshot = OfficialCardPageSnapshot(
            card_id="dm26rp4-SPR002",
            requested_url=official_card_page_url("dm26rp4-SPR002"),
            final_url=official_card_page_url("dm26rp4-SPR002"),
            fetched_at=datetime.now(timezone.utc).isoformat(),
            content_type="text/html", html_bytes=body + b" changed",
            sha256=hashlib.sha256(body).hexdigest(),
        )
        self.assertTrue(any("sha256" in error for error in snapshot.validate()))

    def test_rejects_invalid_timeout(self):
        with patch("duelmasters_ai.rules.official_card_snapshot.urlopen") as mocked_urlopen:
            with self.assertRaises(OfficialCardSourceError):
                fetch_official_card_snapshot("dm26rp4-SPR002", timeout=True)
            mocked_urlopen.assert_not_called()


if __name__ == "__main__": unittest.main()

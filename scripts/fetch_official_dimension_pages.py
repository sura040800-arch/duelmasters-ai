"""Fetch the reviewed Quaon Gerdo physical print pages for offline inspection."""
from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from duelmasters_ai.rules.official_card_snapshot import fetch_official_card_snapshot


INDEX = ROOT / "data" / "official_cards" / "dimension_card_quaon_gerdo.json"
OUTPUT = ROOT / "artifacts" / "official_dimension_cards"


def main() -> None:
    data = json.loads(INDEX.read_text(encoding="utf-8"))
    records = data["physical_card_model"]["printings"]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    manifest = []

    for record in records:
        card_id = record["official_print_id"]
        expected_url = record["official_source_url"]
        snapshot = fetch_official_card_snapshot(card_id)
        if snapshot.requested_url != expected_url:
            raise RuntimeError(f"official URL mismatch for {card_id}")
        if snapshot.validate():
            raise RuntimeError(f"snapshot validation failed for {card_id}")

        filename = f"{card_id}.html"
        (OUTPUT / filename).write_bytes(snapshot.html_bytes)
        manifest.append({
            "official_print_id": card_id,
            "source_url": snapshot.final_url,
            "fetched_at": snapshot.fetched_at,
            "content_type": snapshot.content_type,
            "sha256": snapshot.sha256,
            "html_file": filename,
            "bytes": len(snapshot.html_bytes),
        })

    (OUTPUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Fetched and validated {len(manifest)} official card pages.")


if __name__ == "__main__":
    main()

"""Fetch the reviewed Quaon Gerdo physical print pages for offline inspection."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_MODULE_PATH = ROOT / "duelmasters_ai" / "rules" / "official_card_snapshot.py"
spec = importlib.util.spec_from_file_location("official_card_snapshot_standalone", SNAPSHOT_MODULE_PATH)
if spec is None or spec.loader is None:
    raise RuntimeError("Could not load the official card snapshot module")
snapshot_module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = snapshot_module
spec.loader.exec_module(snapshot_module)
fetch_official_card_snapshot = snapshot_module.fetch_official_card_snapshot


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

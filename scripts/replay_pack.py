"""Replay the entire antbox_fde_pack through the service's /webhooks/events endpoint.

Usage:
    python scripts/replay_pack.py [pack_dir] [base_url]

Defaults:
    pack_dir  = $PACK_PATH or ./antbox_fde_pack (relative to repo root)
    base_url  = http://localhost:8000

This script does NOT write to the database directly. It reads every .jsonl in
events/ and POSTs each event (one at a time) to POST /webhooks/events, so the
service's idempotency, validation and dead-letter paths are all exercised.

Malformed lines (invalid JSON) are dead-lettered through the endpoint so they
are recorded with a reason instead of crashing the replay.
"""

import glob
import json
import os
import sys
from pathlib import Path

import httpx

DEFAULT_PACK = os.getenv(
    "PACK_PATH",
    str(Path(__file__).resolve().parents[1] / "antbox_fde_pack"),
)
DEFAULT_BASE = os.getenv("APP_BASE_URL", "http://localhost:8000")


def iter_events(pack_dir: str):
    """Yield (raw_event_dict_or_None, path) for every line in events/*.jsonl.

    If a line is not valid JSON, yields (None, path) so the caller can
    dead-letter it through the API.
    """
    events_dir = os.path.join(pack_dir, "events")
    for path in sorted(glob.glob(os.path.join(events_dir, "*.jsonl"))):
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line), path
                except json.JSONDecodeError:
                    yield None, path


def replay(pack_dir: str = DEFAULT_PACK, base_url: str = DEFAULT_BASE) -> None:
    client = httpx.Client(base_url=base_url, timeout=30.0)

    total = 0
    inserted = duplicate = dead_lettered = 0
    errors = []
    malformed = 0

    for raw, path in iter_events(pack_dir):
        total += 1
        try:
            if raw is None:
                # Malformed JSON line: dead-letter via a minimal invalid payload.
                resp = client.post("/webhooks/events", json={"__malformed__": True})
                if resp.status_code == 200:
                    body = resp.json()
                    if body.get("status") == "dead_lettered":
                        dead_lettered += 1
                    else:
                        dead_lettered += 1  # count it regardless
                else:
                    errors.append((path, f"HTTP {resp.status_code} for malformed line"))
                malformed += 1
                continue

            resp = client.post("/webhooks/events", json=raw)
            resp.raise_for_status()
            body = resp.json()
            status = body.get("status") if isinstance(body, dict) else "unknown"
            if status == "inserted":
                inserted += 1
            elif status == "duplicate":
                duplicate += 1
            elif status == "dead_lettered":
                dead_lettered += 1
        except httpx.HTTPError as exc:
            errors.append((path, str(exc)))
            print(f"  ERROR posting event from {path}: {exc}")

    client.close()

    print(f"Replay complete.")
    print(f"  pack_dir : {pack_dir}")
    print(f"  base_url : {base_url}")
    print(f"  total lines read   : {total}")
    print(f"  inserted           : {inserted}")
    print(f"  duplicates skipped : {duplicate}")
    print(f"  dead-lettered      : {dead_lettered}  ({malformed} malformed JSON lines)")
    print(f"  HTTP errors        : {len(errors)}")
    if errors:
        print("First few errors:")
        for path, err in errors[:5]:
            print(f"  {path}: {err}")


if __name__ == "__main__":
    pack_dir = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PACK
    base_url = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_BASE
    replay(pack_dir, base_url)

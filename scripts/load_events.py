"""Load all pipeline events directly into PostgreSQL (fast path).

This loads every event from the pack into the `events` table idempotently,
plus dead-letters malformed JSON lines. It's used for initial data loading;
the HTTP replay_pack.py remains the canonical idempotent replay path.
"""

import csv
import glob
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

import db
from ingest import normalize, validate

PACK_PATH = os.getenv(
    "PACK_PATH",
    "C:/Users/Sania/AppData/Local/Temp/opencode/antbox_fde_pack/antbox_fde_pack",
)


def _parse_ts(ts):
    if ts is None:
        return None
    if isinstance(ts, (int, float)):
        return datetime.fromtimestamp(ts / 1000.0, tz=timezone.utc)
    if isinstance(ts, str):
        try:
            return datetime.fromisoformat(ts.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def load_events():
    conn = db.get_conn()
    try:
        with conn, conn.cursor() as cur:
            total = inserted = duplicate = dead_lettered = malformed = 0
            seen = set()

            # Load already-processed IDs for idempotency
            cur.execute("SELECT event_id FROM processed_events")
            seen = {row[0] for row in cur.fetchall()}

            events_dir = os.path.join(PACK_PATH, "events")
            for path in sorted(glob.glob(os.path.join(events_dir, "*.jsonl"))):
                with open(path, "r", encoding="utf-8") as fh:
                    for line in fh:
                        line = line.strip()
                        if not line:
                            continue
                        total += 1
                        try:
                            raw = json.loads(line)
                        except json.JSONDecodeError:
                            cur.execute(
                                "INSERT INTO dead_letter_events (event_id, reason, raw) VALUES (%s,%s,%s)",
                                (None, "malformed JSON", json.dumps(line)),
                            )
                            dead_lettered += 1
                            malformed += 1
                            continue

                        normalized, reason = normalize(raw)
                        if reason is not None:
                            eid = raw.get("id") or raw.get("event_id")
                            cur.execute(
                                "INSERT INTO dead_letter_events (event_id, reason, raw) VALUES (%s,%s,%s)",
                                (eid, reason, json.dumps(raw)),
                            )
                            dead_lettered += 1
                            continue

                        eid = normalized["event_id"]
                        if eid in seen:
                            duplicate += 1
                            continue

                        # Validate
                        vr = validate(normalized)
                        if vr is not None:
                            cur.execute(
                                "INSERT INTO dead_letter_events (event_id, reason, raw) VALUES (%s,%s,%s)",
                                (eid, vr, json.dumps(raw)),
                            )
                            dead_lettered += 1
                            continue

                        ts_iso = normalized["ts"].isoformat()
                        cur.execute(
                            """INSERT INTO events
                                (event_id, type, candidate_id, account, requirement_id, ts,
                                 source_schema, payload, raw)
                             VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                             ON CONFLICT (event_id) DO NOTHING""",
                            (
                                normalized["event_id"],
                                normalized["type"],
                                normalized["candidate_id"],
                                normalized["account"],
                                normalized["requirement_id"],
                                ts_iso,
                                normalized["source_schema"],
                                json.dumps(normalized["payload"]),
                                json.dumps({**normalized, "ts": ts_iso}),
                            ),
                        )
                        cur.execute(
                            "INSERT INTO processed_events (event_id) VALUES (%s) ON CONFLICT (event_id) DO NOTHING",
                            (eid,),
                        )
                        seen.add(eid)
                        inserted += 1

        print(f"Total lines read: {total}")
        print(f"Inserted: {inserted}")
        print(f"Duplicates: {duplicate}")
        print(f"Dead-lettered: {dead_lettered} ({malformed} malformed JSON)")
    finally:
        conn.close()


if __name__ == "__main__":
    load_events()

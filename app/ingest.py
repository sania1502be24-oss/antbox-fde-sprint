"""Event ingestion: parse both schema versions, validate, deduplicate, dead-letter malformed events.

Two schema versions arrive in the pack:
  v1 (flat):  {event_id, type, candidate_id, account, requirement_id, ts, payload}
  v2 (nested):{schema_version, id, event_type, occurred_at(epoch ms),
               data:{candidate:{id}, account_code, req_id, ...}}

Normalization maps both to a single internal dict so the rest of the service
(schema, views, digest) only ever sees one shape.

Malformed events (bad JSON, missing required fields, unknown type) are inserted
into dead_letter_events with a reason and are NOT stored in events.
"""

from typing import Any, Dict, Optional, Tuple
import json
from datetime import datetime, timezone

REQUIRED_V1 = ("event_id", "type", "ts")
KNOWN_TYPES = {
    "application_received", "sprint_submitted", "shortlisted",
    "interview_scheduled", "interview_attended", "offer_sent",
    "deployed", "offboarded",
}
V2_TYPES = {
    "interview.feedback_added",  # v2-only event type observed in the pack
}
# Map v2 dot-notation event types to canonical v1 types.
V2_TO_V1_TYPE = {
    "candidate.shortlisted": "shortlisted",
    "interview.scheduled": "interview_scheduled",
    "sprint.submitted": "sprint_submitted",
    "application.received": "application_received",
    "interview.completed": "interview_attended",
    "offer.sent": "offer_sent",
    "placement.confirmed": "deployed",
    "placement.ended": "offboarded",
}


def _parse_ts(ts: Any) -> Optional[datetime]:
    """Parse an ISO-8601 timestamp (with offset) or epoch-milliseconds int."""
    if ts is None:
        return None
    if isinstance(ts, (int, float)):
        try:
            return datetime.fromtimestamp(ts / 1000.0, tz=timezone.utc)
        except (ValueError, OSError, OverflowError):
            return None
    if isinstance(ts, str):
        s = ts.strip()
        if not s:
            return None
        # Python 3.11 fromisoformat handles offsets like +05:30 / -07:00 / Z
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
        if dt.tzinfo is None:
            # Treat naive timestamps as UTC so comparisons stay consistent.
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    return None


def normalize(raw: Any) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Normalize a raw event into a common dict.

    Returns (normalized_dict, None) on success, or (None, reason) if the event
    is malformed and should be dead-lettered.
    """
    if not isinstance(raw, dict):
        return None, "event is not a JSON object"

    # ---------- v2 (nested) ----------
    if "schema_version" in raw or "event_type" in raw:
        eid = raw.get("id")
        etype = raw.get("event_type")
        # Map v2 dot-notation types to canonical v1 types.
        if etype in V2_TO_V1_TYPE:
            etype = V2_TO_V1_TYPE[etype]
        ts = _parse_ts(raw.get("occurred_at"))
        data = raw.get("data") or {}
        candidate = data.get("candidate") or {}
        candidate_id = candidate.get("id") or data.get("candidate_id")
        account = data.get("account_code") or data.get("account")
        requirement_id = data.get("req_id") or data.get("requirement_id")
        payload = {k: v for k, v in data.items() if k not in ("candidate", "account_code", "req_id", "candidate_id")}
        schema_version = 2

        if not eid:
            return None, "v2 event missing id"
        if not etype:
            return None, "v2 event missing event_type"
        if ts is None:
            return None, "v2 event missing/invalid occurred_at"

        return {
            "event_id": str(eid),
            "type": etype,
            "candidate_id": candidate_id,
            "account": account,
            "requirement_id": requirement_id,
            "ts": ts,
            "payload": payload,
            "source_schema": schema_version,
        }, None

    # ---------- v1 (flat) ----------
    eid = raw.get("event_id")
    etype = raw.get("type")
    ts = _parse_ts(raw.get("ts"))

    if not eid:
        return None, "v1 event missing event_id"
    if not etype:
        return None, "v1 event missing type"
    if ts is None:
        return None, "v1 event missing/invalid ts"

    return {
        "event_id": str(eid),
        "type": etype,
        "candidate_id": raw.get("candidate_id"),
        "account": raw.get("account"),
        "requirement_id": raw.get("requirement_id"),
        "ts": ts,
        "payload": raw.get("payload") or {},
        "source_schema": 1,
    }, None


def validate(normalized: Dict[str, Any]) -> Optional[str]:
    """Return a rejection reason if the normalized event is invalid, else None."""
    etype = normalized.get("type")
    if etype not in KNOWN_TYPES and etype not in V2_TYPES:
        return f"unknown event type: {etype!r}"
    # A scheduled interview must carry a slot; otherwise we cannot count it.
    if etype == "interview_scheduled" and not normalized.get("payload", {}).get("slot_start"):
        return "interview_scheduled missing slot_start"
    return None


def insert_event(conn, normalized: Dict[str, Any]) -> bool:
    """Insert an event idempotently. Returns True if newly inserted, False if duplicate."""
    event_id = normalized["event_id"]
    ts_iso = normalized["ts"].isoformat()
    raw_serializable = {**normalized, "ts": ts_iso}
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO events
                (event_id, type, candidate_id, account, requirement_id, ts,
                 source_schema, payload, raw)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (event_id) DO NOTHING
            """,
            (
                normalized["event_id"],
                normalized["type"],
                normalized["candidate_id"],
                normalized["account"],
                normalized["requirement_id"],
                normalized["ts"],
                normalized["source_schema"],
                json.dumps(normalized["payload"]),
                json.dumps(raw_serializable),
            ),
        )
        inserted = cur.rowcount == 1
    if inserted:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO processed_events (event_id) VALUES (%s) ON CONFLICT (event_id) DO NOTHING",
                (event_id,),
            )
    return inserted


def dead_letter(conn, event_id: Optional[str], reason: str, raw: Any) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO dead_letter_events (event_id, reason, raw)
            VALUES (%s, %s, %s)
            """,
            (event_id, reason, json.dumps(raw) if not isinstance(raw, str) else raw),
        )

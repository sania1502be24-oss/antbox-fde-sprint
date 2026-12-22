"""Tests for event ingestion (A): idempotency, schema versions, malformed,
out-of-order stage tracking. These are the P0 'get the data in, once and
correct' requirements."""

import pytest
from psycopg2.extras import RealDictCursor

from app.ingest import normalize, validate, insert_event, dead_letter
from app.db import event_already_processed, mark_processed


V1_EVENT = {
    "event_id": "evt_test_001",
    "type": "interview_scheduled",
    "candidate_id": "C_TEST_001",
    "account": "GAMMA",
    "requirement_id": "R_TEST_001",
    "ts": "2026-10-06T05:42:49+05:30",
    "payload": {"slot_start": "2026-10-09T10:00:00+05:30", "slot_timezone": "Asia/Kolkata"},
}

V2_EVENT = {
    "schema_version": 2,
    "id": "evt_test_002",
    "event_type": "interview_scheduled",
    "occurred_at": 1775589769000,
    "data": {
        "candidate": {"id": "C_TEST_002"},
        "account_code": "ALPHA",
        "req_id": "R_TEST_002",
        "slot_start": "2026-10-09T11:00:00-07:00",
        "slot_timezone": "America/Los_Angeles",
    },
}


def test_normalize_v1():
    n, reason = normalize(V1_EVENT)
    assert reason is None
    assert n["event_id"] == "evt_test_001"
    assert n["type"] == "interview_scheduled"
    assert n["source_schema"] == 1
    assert n["candidate_id"] == "C_TEST_001"


def test_normalize_v2():
    n, reason = normalize(V2_EVENT)
    assert reason is None
    assert n["event_id"] == "evt_test_002"
    assert n["type"] == "interview_scheduled"
    assert n["source_schema"] == 2
    assert n["account"] == "ALPHA"
    assert n["candidate_id"] == "C_TEST_002"
    assert n["ts"] is not None


def test_normalize_malformed_missing_id():
    bad = dict(V1_EVENT); bad.pop("event_id")
    n, reason = normalize(bad)
    assert n is None
    assert "missing" in reason


def test_normalize_malformed_not_object():
    n, reason = normalize("not an object")
    assert n is None
    assert reason is not None


def test_validate_unknown_type():
    bad = dict(V1_EVENT); bad["type"] = "not_a_real_type"
    n, _ = normalize(bad)
    assert validate(n) is not None


def test_insert_idempotent_duplicate(conn):
    n, _ = normalize(V1_EVENT)
    first = insert_event(conn, n)
    second = insert_event(conn, n)
    assert first is True
    assert second is False
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM events WHERE event_id=%s", (n["event_id"],))
        assert cur.fetchone()[0] == 1


def test_duplicate_marked_processed(conn):
    n, _ = normalize(V1_EVENT)
    insert_event(conn, n)
    assert event_already_processed(conn, n["event_id"]) is True


def test_out_of_order_stage_tracks_latest_ts(conn):
    """Stage must reflect the latest event TIME, not arrival order."""
    e1 = dict(V1_EVENT, event_id="evt_stage_a", type="shortlisted",
              ts="2026-10-05T10:00:00+05:30")
    e2 = dict(V1_EVENT, event_id="evt_stage_b", type="interview_scheduled",
              ts="2026-10-04T09:00:00+05:30")  # happened earlier but arrives second
    insert_event(conn, normalize(e1)[0])
    insert_event(conn, normalize(e2)[0])
    with conn.cursor() as cur:
        cur.execute("SELECT current_stage FROM candidate_current_stage WHERE candidate_id=%s",
                    (V1_EVENT["candidate_id"],))
        row = cur.fetchone()
    assert row is not None
    assert row[0] == "shortlisted", "latest ts wins regardless of insert order"


def test_malformed_dead_lettered(conn):
    """Malformed JSON-ish payloads go to dead_letter_events, never crash."""
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM dead_letter_events")
        before = cur.fetchone()[0]
    dead_letter(conn, "evt_malformed", "bad json", {"raw": "..."})
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM dead_letter_events")
        after = cur.fetchone()[0]
    assert after == before + 1


def test_candidate_stage_view(conn):
    n, _ = normalize(V1_EVENT)
    insert_event(conn, n)
    with conn.cursor() as cur:
        cur.execute("SELECT current_stage FROM candidate_current_stage WHERE candidate_id=%s",
                    (V1_EVENT["candidate_id"],))
        assert cur.fetchone()[0] == "interview_scheduled"

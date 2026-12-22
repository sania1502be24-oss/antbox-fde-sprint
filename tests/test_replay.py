"""Replay idempotency test (A): loading the same pack twice leaves the DB unchanged.

Uses TestClient against the in-process app (no separate server needed).
init_db() on startup needs PostgreSQL running.
"""

from fastapi.testclient import TestClient

from app.main import app


def test_replay_twice_same_state():
    client = TestClient(app)

    import uuid
    eid = f"evt_replay_{uuid.uuid4().hex[:12]}"
    event = {
        "event_id": eid,
        "type": "shortlisted",
        "candidate_id": "C00099",
        "account": "GAMMA",
        "requirement_id": "R-GAMMA-001",
        "ts": "2026-10-05T22:10:53+05:30",
        "payload": {"by": "test", "run_id": "run_test"},
    }
    r1 = client.post("/webhooks/events", json=event)
    r2 = client.post("/webhooks/events", json=event)
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["status"] == "inserted"
    assert r2.json()["status"] == "duplicate"

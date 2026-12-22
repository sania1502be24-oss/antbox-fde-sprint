"""Additional ingestion + stage tests to round out the suite (>=15 total)."""


def test_offboarded_ends_stage(conn):
    from app.ingest import normalize, insert_event
    base = {
        "event_id": "evt_off_a", "type": "deployed", "candidate_id": "C_TEST_OFF",
        "account": "GAMMA", "requirement_id": "R_TEST_OFF",
        "ts": "2026-04-09T00:00:00+05:30",
        "payload": {"start_date": "2026-04-09", "end_date": "2026-08-27"},
    }
    off = dict(base, event_id="evt_off_b", type="offboarded",
               ts="2026-08-27T00:00:00+05:30",
               payload={"deployment_id": "D_TEST_OFF", "end_date": "2026-08-27"})
    insert_event(conn, normalize(base)[0])
    insert_event(conn, normalize(off)[0])
    with conn.cursor() as cur:
        cur.execute("SELECT current_stage FROM candidate_current_stage WHERE candidate_id=%s",
                    ("C_TEST_OFF",))
        assert cur.fetchone()[0] == "offboarded"


def test_v2_feedback_event_normalized(conn):
    from app.ingest import normalize, insert_event
    v2 = {
        "schema_version": 2,
        "id": "evt_v2_fb",
        "event_type": "interview.feedback_added",
        "occurred_at": 1791266767693,
        "data": {"candidate": {"id": "C_TEST_V2"}, "account_code": "beta",
                 "req_id": "R_TEST_V2", "by": "matching_agent"},
    }
    n, reason = normalize(v2)
    assert reason is None
    assert n["type"] == "interview.feedback_added"
    assert n["source_schema"] == 2
    insert_event(conn, n)
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM events WHERE event_id=%s", ("evt_v2_fb",))
        assert cur.fetchone()[0] == 1

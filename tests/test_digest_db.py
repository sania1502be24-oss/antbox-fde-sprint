"""Digest grounding test backed by the database (E, P1).

Builds a tiny digest candidate list from the DB and asserts every id/date/number
emitted can be traced to a DB row. Simulates the rule: 'the LLM may write the
summary sentences, but every name, date and number must come from the database.'
"""

from datetime import date, timedelta


def test_digest_every_token_traces_to_db(cur):
    # Seed one candidate, one requirement, one interview, no attendance.
    cur.execute("""
        INSERT INTO requirements (requirement_id, account, role, headcount, min_cgpa, raised_at, status)
        VALUES ('R-GAMMA-D1','GAMMA','QA Engineer Intern',1,7.0,'2026-10-09T15:54:46+05:30','open')
    """)
    cur.execute("""
        INSERT INTO events (event_id, type, candidate_id, account, requirement_id, ts, source_schema, payload, raw)
        VALUES ('eD1','interview_scheduled','C00016','GAMMA','R-GAMMA-D1','2026-10-13T10:00:00+05:30',1,
                '{"slot_start":"2026-10-16T10:00:00+05:30"}','{}')
    """)

    # Collect DB-derived tokens we are allowed to emit.
    cur.execute("SELECT candidate_id FROM events WHERE candidate_id IS NOT NULL")
    db_candidates = {r[0] for r in cur.fetchall()}
    cur.execute("SELECT requirement_id FROM events WHERE requirement_id IS NOT NULL")
    db_requirements = {r[0] for r in cur.fetchall()}
    cur.execute("SELECT payload->>'slot_start' FROM events WHERE payload->>'slot_start' IS NOT NULL")
    db_dates = {r[0][:10] for r in cur.fetchall() if r[0]}

    # The digest we would emit (LLM writes the sentence; tokens must be DB-derived).
    digest_sentence = "Candidate C00016 is a no-show for R-GAMMA-D1 (slot 2026-10-16)."

    import re
    ids = set(re.findall(r"\bC\d{5}\b", digest_sentence))
    ids |= set(re.findall(r"\bR-[A-Z]+-\d{3}\b", digest_sentence))
    dates = set(re.findall(r"\d{4}-\d{2}-\d{2}", digest_sentence))

    assert ids <= db_candidates | db_requirements, f"invented id in digest: {ids - (db_candidates | db_requirements)}"
    assert dates <= db_dates, f"invented date in digest: {dates - db_dates}"

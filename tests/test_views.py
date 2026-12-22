"""Tests for the three promised-number SQL views (B).

These run the actual views against a seeded database and assert the views
execute and return shaped rows. Hand-checkable per-account spot checks live in
DIAGNOSIS.md.
"""

import pytest


def _seed_basic(cur):
    """Insert a minimal requirements + events fixture so the views have data."""
    cur.execute("""
        INSERT INTO requirements (requirement_id, account, role, headcount, min_cgpa, raised_at, status) VALUES
        ('R-ALPHA-T1','ALPHA','QA Engineer Intern',1,8.0,'2026-10-06T04:43:43+05:30','open'),
        ('R-BETA-T1','BETA','Implementation Intern',1,7.5,'2026-10-08T12:56:50+05:30','open'),
        ('R-GAMMA-T1','GAMMA','Implementation Intern',1,7.0,'2026-10-05T13:33:36+05:30','open')
    """)
    cur.execute("""
        INSERT INTO deployments (deployment_id, candidate_id, account, role, start_date, end_date, sprint_score) VALUES
        ('D-BETA-T1','C90001','BETA','Data Analyst Intern','2026-07-09',NULL,94)
    """)
    # ALPHA: 3 interviews scheduled within 5 business days, in-hours -> met
    cur.execute("""
        INSERT INTO events (event_id, type, candidate_id, account, requirement_id, ts, source_schema, payload, raw) VALUES
        ('eA1','interview_scheduled','C1','ALPHA','R-ALPHA-T1','2026-10-07T10:00:00-07:00',1,
         '{"slot_start":"2026-10-09T10:00:00-07:00"}','{}'),
        ('eA2','interview_scheduled','C2','ALPHA','R-ALPHA-T1','2026-10-07T11:00:00-07:00',1,
         '{"slot_start":"2026-10-09T11:00:00-07:00"}','{}'),
        ('eA3','interview_scheduled','C3','ALPHA','R-ALPHA-T1','2026-10-07T12:00:00-07:00',1,
         '{"slot_start":"2026-10-09T12:00:00-07:00"}','{}')
    """)
    # GAMMA: 1 interview scheduled, no attended -> 1 no-show
    cur.execute("""
        INSERT INTO events (event_id, type, candidate_id, account, requirement_id, ts, source_schema, payload, raw) VALUES
        ('eG1','interview_scheduled','CG1','GAMMA','R-GAMMA-T1','2026-10-06T05:42:49+05:30',1,
         '{"slot_start":"2026-10-09T10:00:00+05:30"}','{}')
    """)


def test_alpha_view_executes(cur):
    _seed_basic(cur)
    cur.execute("SELECT * FROM alpha_met_weekly ORDER BY week_start")
    rows = cur.fetchall()
    assert len(rows) >= 1
    cols = {d[0] for d in cur.description}
    assert {"week_start", "raised_count", "met_count", "met_ratio"} <= cols


def test_beta_view_executes(cur):
    _seed_basic(cur)
    cur.execute("SELECT * FROM beta_retained_weekly ORDER BY week_start")
    rows = cur.fetchall()
    assert len(rows) >= 1
    cols = {d[0] for d in cur.description}
    assert {"week_start", "deployed_count", "retained_count", "retention_ratio"} <= cols


def test_gamma_view_executes(cur):
    _seed_basic(cur)
    cur.execute("SELECT * FROM gamma_no_show_weekly ORDER BY week_start")
    rows = cur.fetchall()
    assert len(rows) >= 1
    cols = {d[0] for d in cur.description}
    assert {"week_start", "interview_count", "no_show_count", "no_show_ratio"} <= cols


def test_week_on_week_checks_run(cur):
    _seed_basic(cur)
    # These should not raise; they return move diagnostics.
    cur.execute(open("sql/checks.sql").read())
    rows = cur.fetchall()
    assert isinstance(rows, list)

"""Database connection and schema initialization for the AntBox FDE event service.

PostgreSQL is the storage backend. Every raw pipeline event is stored exactly once
(idempotently by event_id). Malformed / unparseable events go to a dead-letter
table so the service never crashes or silently drops data.

The candidate "current stage" is derived as a SQL view, not cached, so it is always
correct even when events arrive out of order.
"""

import os
from dotenv import load_dotenv
import psycopg2
from psycopg2.extras import RealDictCursor

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg2://antbox:antbox@localhost:5432/antbox")
# psycopg2 wants postgresql:// not postgresql+psycopg2://
DB_DSN = DATABASE_URL.replace("postgresql+psycopg2://", "postgresql://")


def get_conn():
    return psycopg2.connect(DB_DSN)


SCHEMA_SQL = """
-- Raw events. event_id is the natural idempotency key.
CREATE TABLE IF NOT EXISTS events (
    event_id        TEXT PRIMARY KEY,
    type            TEXT,
    candidate_id    TEXT,
    account         TEXT,
    requirement_id  TEXT,
    ts              TIMESTAMPTZ,
    source_schema   INT,            -- 1 = flat v1, 2 = nested v2
    payload         JSONB,
    raw             JSONB NOT NULL,
    received_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_events_candidate ON events(candidate_id);
CREATE INDEX IF NOT EXISTS idx_events_account   ON events(account);
CREATE INDEX IF NOT EXISTS idx_events_type      ON events(type);
CREATE INDEX IF NOT EXISTS idx_events_ts        ON events(ts);

-- Dead-letter table for malformed / unparseable events.
CREATE TABLE IF NOT EXISTS dead_letter_events (
    id            BIGSERIAL PRIMARY KEY,
    event_id      TEXT,
    reason        TEXT NOT NULL,
    raw           JSONB NOT NULL,
    received_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_deadletter_event_id ON dead_letter_events(event_id);

-- Idempotency ledger: records that a given event_id has been processed.
-- (events.PK already enforces this, but an explicit ledger makes the contract
-- obvious and lets us record a normalized form if needed later.)
CREATE TABLE IF NOT EXISTS processed_events (
    event_id   TEXT PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Current stage per candidate, derived by replaying events in event-time order.
-- RULE (documented in ASSUMPTIONS.md):
--   For each candidate, consider all deduplicated events sorted by ts (event time,
--   NOT arrival time). The current stage is the type of the event with the latest
--   ts. Ties are broken deterministically by event_id. This makes the stage
--   correct regardless of the order events arrive in.
CREATE OR REPLACE VIEW candidate_current_stage AS
WITH ranked AS (
    SELECT
        candidate_id,
        type,
        ts,
        event_id,
        ROW_NUMBER() OVER (
            PARTITION BY candidate_id
            ORDER BY ts DESC NULLS LAST, event_id DESC
        ) AS rn
    FROM events
    WHERE candidate_id IS NOT NULL
)
SELECT candidate_id, type AS current_stage, ts AS stage_at, event_id AS stage_event_id
FROM ranked
WHERE rn = 1;

-- Static reference tables (loaded from requirements.csv and deployments.csv).
-- These tables may be empty if the data pack is not available, but the views
-- will still work (returning empty results).
CREATE TABLE IF NOT EXISTS requirements (
    requirement_id TEXT PRIMARY KEY,
    account        TEXT NOT NULL,
    role           TEXT,
    headcount      INT,
    min_cgpa       NUMERIC,
    raised_at      TIMESTAMPTZ NOT NULL,
    status         TEXT
);

CREATE TABLE IF NOT EXISTS deployments (
    deployment_id TEXT PRIMARY KEY,
    candidate_id  TEXT NOT NULL,
    account       TEXT NOT NULL,
    role          TEXT,
    start_date    DATE NOT NULL,
    end_date      DATE,
    sprint_score  INT
);

CREATE INDEX IF NOT EXISTS idx_requirements_account ON requirements(account);
CREATE INDEX IF NOT EXISTS idx_requirements_raised ON requirements(raised_at);
CREATE INDEX IF NOT EXISTS idx_deployments_candidate ON deployments(candidate_id);
CREATE INDEX IF NOT EXISTS idx_deployments_account ON deployments(account);

-- ALPHA promised number: met requirements / requirements raised that week.
CREATE OR REPLACE VIEW alpha_met_weekly AS
WITH params AS (
    SELECT
        (SELECT max(ts) FROM events) AS data_end,
        'America/Los_Angeles'::text AS tz,
        '09:00:00'::time AS slot_lo,
        '17:00:00'::time AS slot_hi
),
reqs AS (
    SELECT
        r.requirement_id,
        r.raised_at,
        (r.raised_at AT TIME ZONE p.tz) AS raised_local,
        add_business_days(r.raised_at, 5, p.tz) AS deadline_ts,
        p.tz
    FROM requirements r
    CROSS JOIN params p
    WHERE r.account = 'ALPHA'
),
latest_sched AS (
    SELECT DISTINCT ON (e.requirement_id, e.candidate_id)
        e.requirement_id,
        e.candidate_id,
        e.ts AS scheduled_at,
        (e.payload->>'slot_start')::timestamptz AS slot_start
    FROM events e
    WHERE e.account = 'ALPHA'
      AND e.type = 'interview_scheduled'
      AND e.requirement_id IS NOT NULL
      AND e.candidate_id IS NOT NULL
    ORDER BY e.requirement_id, e.candidate_id, e.ts DESC
),
cand_deployments AS (
    SELECT d.candidate_id, d.account AS dep_account, d.start_date, d.end_date
    FROM deployments d
    UNION
    SELECT e.candidate_id,
           e.account,
           (e.payload->>'start_date')::date,
           NULL
    FROM events e
    WHERE e.type = 'deployed' AND e.candidate_id IS NOT NULL
),
blocked_candidates AS (
    SELECT DISTINCT ls.requirement_id, ls.candidate_id
    FROM latest_sched ls
    JOIN reqs r ON r.requirement_id = ls.requirement_id
    CROSS JOIN params p
    JOIN cand_deployments cd
      ON cd.candidate_id = ls.candidate_id
     AND cd.dep_account <> 'ALPHA'
     AND cd.start_date <= (ls.scheduled_at AT TIME ZONE p.tz)::date
     AND (cd.end_date IS NULL OR (ls.scheduled_at AT TIME ZONE p.tz)::date <= cd.end_date)
),
valid_sched AS (
    SELECT ls.requirement_id, ls.candidate_id
    FROM latest_sched ls
    JOIN reqs r ON r.requirement_id = ls.requirement_id
    CROSS JOIN params p
    WHERE ls.scheduled_at <= r.deadline_ts
      AND (ls.slot_start AT TIME ZONE p.tz)::time BETWEEN p.slot_lo AND p.slot_hi
      AND EXTRACT(dow FROM (ls.slot_start AT TIME ZONE p.tz)) BETWEEN 1 AND 5
      AND NOT EXISTS (
          SELECT 1 FROM blocked_candidates b
          WHERE b.requirement_id = ls.requirement_id
            AND b.candidate_id = ls.candidate_id
      )
),
met_reqs AS (
    SELECT requirement_id
    FROM valid_sched
    GROUP BY requirement_id
    HAVING count(DISTINCT candidate_id) >= 3
),
raised_week AS (
    SELECT
        date_trunc('week', raised_at AT TIME ZONE p.tz)::date AS week_start,
        count(*) FILTER (WHERE r.deadline_ts <= (SELECT data_end FROM params)) AS raised_count,
        count(*) FILTER (WHERE m.requirement_id IS NOT NULL AND r.deadline_ts <= (SELECT data_end FROM params)) AS met_count
    FROM reqs r
    LEFT JOIN met_reqs m ON m.requirement_id = r.requirement_id
    CROSS JOIN params p
    WHERE r.deadline_ts <= (SELECT data_end FROM params)
    GROUP BY 1
)
SELECT
    week_start,
    raised_count,
    met_count,
    CASE WHEN raised_count = 0 THEN NULL
         ELSE round(met_count::numeric / raised_count, 4) END AS met_ratio
FROM raised_week
ORDER BY week_start;

-- BETA promised number: retained deployments / deployments whose day 90 falls in that week.
CREATE OR REPLACE VIEW beta_retained_weekly AS
WITH tz AS (
    SELECT 'Europe/Berlin'::text AS zone
),
all_deployments AS (
    SELECT deployment_id, candidate_id, account, start_date, end_date
    FROM deployments
    WHERE account = 'BETA'
    UNION
    SELECT deployment_id, candidate_id, account, start_date, end_date
    FROM (
        SELECT
            (e.payload->>'deployment_id') AS deployment_id,
            e.candidate_id,
            e.account,
            (e.payload->>'start_date')::date AS start_date,
            NULL::date AS end_date,
            ROW_NUMBER() OVER (
                PARTITION BY e.payload->>'deployment_id'
                ORDER BY e.ts DESC
            ) AS rn
        FROM events e
        WHERE e.type = 'deployed'
          AND e.account = 'BETA'
          AND e.payload->>'deployment_id' IS NOT NULL
    ) latest_event
    WHERE rn = 1
),
with_day90 AS (
    SELECT
        deployment_id,
        candidate_id,
        account,
        start_date,
        end_date,
        (start_date + interval '90 days')::date AS day90,
        date_trunc('week', ((start_date + interval '90 days')::date AT TIME ZONE tz.zone))::date AS week_start
    FROM all_deployments
    CROSS JOIN tz
),
in_window AS (
    SELECT *
    FROM with_day90
    WHERE week_start >= DATE '2026-10-05'
      AND week_start <= DATE '2026-11-29'
)
SELECT
    week_start,
    count(*) AS deployed_count,
    count(*) FILTER (WHERE end_date IS NULL OR end_date > day90) AS retained_count,
    CASE WHEN count(*) = 0 THEN NULL
         ELSE round((count(*) FILTER (WHERE end_date IS NULL OR end_date > day90))::numeric
                    / count(*), 4) END AS retention_ratio
FROM in_window
GROUP BY week_start
ORDER BY week_start;

-- GAMMA promised number: no-shows / interviews whose slot started that week.
CREATE OR REPLACE VIEW gamma_no_show_weekly AS
WITH tz AS (
    SELECT 'Asia/Kolkata'::text AS zone
),
latest_sched AS (
    SELECT DISTINCT ON (e.candidate_id, e.requirement_id)
        e.candidate_id,
        e.requirement_id,
        e.ts AS scheduled_at,
        (e.payload->>'slot_start')::timestamptz AS slot_start
    FROM events e
    WHERE e.account = 'GAMMA'
      AND e.type = 'interview_scheduled'
      AND e.candidate_id IS NOT NULL
      AND e.requirement_id IS NOT NULL
    ORDER BY e.candidate_id, e.requirement_id, e.ts DESC
),
attended_pairs AS (
    SELECT DISTINCT e.candidate_id, e.requirement_id
    FROM events e
    WHERE e.account = 'GAMMA'
      AND e.type = 'interview_attended'
      AND e.candidate_id IS NOT NULL
      AND e.requirement_id IS NOT NULL
),
interviews AS (
    SELECT
        ls.candidate_id,
        ls.requirement_id,
        ls.slot_start,
        date_trunc('week', (ls.slot_start AT TIME ZONE tz.zone))::date AS week_start,
        NOT EXISTS (
            SELECT 1 FROM attended_pairs a
            WHERE a.candidate_id = ls.candidate_id
              AND a.requirement_id = ls.requirement_id
        ) AS is_no_show
    FROM latest_sched ls
    CROSS JOIN tz
),
in_window AS (
    SELECT *
    FROM interviews
    WHERE week_start >= DATE '2026-10-05'
      AND week_start <= DATE '2026-11-29'
)
SELECT
    week_start,
    count(*) AS interview_count,
    count(*) FILTER (WHERE is_no_show) AS no_show_count,
    CASE WHEN count(*) = 0 THEN NULL
         ELSE round((count(*) FILTER (WHERE is_no_show))::numeric / count(*), 4) END AS no_show_ratio
FROM in_window
GROUP BY week_start
ORDER BY week_start;
"""


def init_db(conn=None):
    """Create tables and views. Safe to run repeatedly (idempotent DDL)."""
    own = conn is None
    if own:
        conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(SCHEMA_SQL)
        conn.commit()
    finally:
        if own:
            conn.close()


def event_already_processed(conn, event_id):
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM processed_events WHERE event_id = %s", (event_id,))
        return cur.fetchone() is not None


def mark_processed(conn, event_id):
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO processed_events (event_id) VALUES (%s) ON CONFLICT (event_id) DO NOTHING",
            (event_id,),
        )

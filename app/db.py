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

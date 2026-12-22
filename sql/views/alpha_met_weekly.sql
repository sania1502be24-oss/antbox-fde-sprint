-- ALPHA promised number: met requirements / requirements raised that week.
--
-- Counting rules (contracts.md):
--   * A requirement is MET if >= 3 different candidates have an interview
--     scheduled for it where:
--       - the interview was scheduled (scheduling event time) no later than
--         5 business days after the requirement was raised, in ALPHA's TZ
--         (America/Los_Angeles), Mon-Fri same clock time;
--       - the interview slot starts 09:00-17:00, Mon-Fri, in ALPHA's TZ;
--       - the candidate was NOT in an active deployment at ANOTHER partner when
--         the interview was scheduled.
--   * Rescheduled interviews: only the latest schedule counts (latest by when it
--     happened, i.e. the interview_scheduled ts, not arrival order).
--   * Weekly number = met requirements / requirements raised that week
--     (Monday-Sunday, ALPHA TZ).
--   * A requirement whose 5-business-day deadline falls AFTER the end of the data
--     is PENDING, not missed: leave it out of the denominator.
--
-- Assumptions (see ASSUMPTIONS.md):
--   * "Another partner" means a deployment whose account <> 'ALPHA'. Deployments
--     come from deployments.csv (snapshot 2026-10-04) plus deployed/offboarded
--     events.
--   * End of data = max(ts) across all events.

CREATE OR REPLACE VIEW alpha_met_weekly AS
WITH params AS (
    SELECT
        (SELECT max(ts) FROM events) AS data_end,
        'America/Los_Angeles'::text AS tz,
        '09:00:00'::time AS slot_lo,
        '17:00:00'::time AS slot_hi
),
-- All ALPHA requirements with their raised time converted to LA local date/time.
reqs AS (
    SELECT
        r.requirement_id,
        r.raised_at,
        (r.raised_at AT TIME ZONE p.tz) AS raised_local,
        -- deadline = raised + 5 business days in LA tz (computed by helper below)
        add_business_days(r.raised_at, 5, p.tz) AS deadline_ts,
        p.tz
    FROM requirements r
    CROSS JOIN params p
    WHERE r.account = 'ALPHA'
),
-- Latest interview schedule per (requirement, candidate): "latest by when it
-- happened" = max(ts). Rescheduled duplicates collapse to the latest row.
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
-- Candidate active deployments (start,end) from csv snapshot + events.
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
-- Is a candidate blocked (active deployment at another partner) at a given time?
-- For ALPHA: block if any deployment account <> 'ALPHA' covers scheduled_at.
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
-- Valid candidate schedules: slot in hours, not blocked, scheduled within deadline.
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
-- Met requirements: >= 3 distinct valid candidates.
met_reqs AS (
    SELECT requirement_id
    FROM valid_sched
    GROUP BY requirement_id
    HAVING count(DISTINCT candidate_id) >= 3
),
-- Requirements raised this week (denominator), excluding pending ones.
-- Pending = deadline after end of data -> leave out of denominator.
raised_week AS (
    SELECT
        date_trunc('week', raised_at AT TIME ZONE p.tz)::date AS week_start,
        count(*) FILTER (WHERE r.deadline_ts <= (SELECT data_end FROM params)) AS raised_count,
        count(*) FILTER (WHERE m.requirement_id IS NOT NULL AND r.deadline_ts <= (SELECT data_end FROM params)) AS met_count
    FROM reqs r
    LEFT JOIN met_reqs m ON m.requirement_id = r.requirement_id
    CROSS JOIN params p
    WHERE r.deadline_ts <= (SELECT data_end FROM params)   -- exclude pending from denominator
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

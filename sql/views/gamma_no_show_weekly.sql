-- GAMMA promised number: no-shows / interviews whose slot started that week.
--
-- Counting rules (contracts.md):
--   * Count every interview whose slot started in the week (Monday-Sunday, IST).
--   * Rescheduled interviews: only the latest slot counts.
--   * An interview is a NO-SHOW if there is no attended event for that candidate
--     and requirement.
--   * Weekly number = no-shows / interviews whose slot started that week.
--
-- Assumptions (see ASSUMPTIONS.md):
--   * An interview = one interview_scheduled event. We take the latest schedule
--     per (candidate_id, requirement_id) by interview_scheduled ts.
--   * "No attended event" = no interview_attended event exists for that
--     (candidate_id, requirement_id) pair at all.

CREATE OR REPLACE VIEW gamma_no_show_weekly AS
WITH tz AS (
    SELECT 'Asia/Kolkata'::text AS zone
),
-- Latest interview schedule per (candidate, requirement): rescheduled collapses
-- to the latest schedule by when it happened (ts).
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
-- Did this (candidate, requirement) ever have an attended event?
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
-- Only interviews whose slot started inside the 8-week data window.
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

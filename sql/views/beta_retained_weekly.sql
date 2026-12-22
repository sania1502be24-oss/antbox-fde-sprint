-- BETA promised number: retained deployments / deployments whose day 90 falls
-- in that week (Monday-Sunday).
--
-- Counting rules (contracts.md):
--   * Day 90 of a deployment = start_date + 90 days (calendar days).
--   * A deployment is RETAINED if it had not ended on or before day 90
--     (end_date IS NULL OR end_date > day90).
--   * Weekly number = retained deployments / deployments whose day 90 falls in
--     that week (Monday-Sunday, Europe/Berlin).
--
-- Deployments come from deployments.csv (snapshot 2026-10-04) plus deployed
-- events after that. Deduped by deployment_id.
--
-- Assumptions (see ASSUMPTIONS.md):
--   * Week bucketing uses Europe/Berlin local time.
--   * For event-sourced deployments, start_date comes from payload.start_date.

CREATE OR REPLACE VIEW beta_retained_weekly AS
WITH tz AS (
    SELECT 'Europe/Berlin'::text AS zone
),
-- Unified deployment list: csv snapshot + post-snapshot deployed events,
-- deduped by deployment_id (csv wins on conflict).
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
          AND NOT EXISTS (
              SELECT 1 FROM deployments d
              WHERE d.deployment_id = (e.payload->>'deployment_id')
          )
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
        -- which week (Monday) does day 90 fall in, in Berlin time
        date_trunc('week', ((start_date + interval '90 days')::date AT TIME ZONE tz.zone))::date AS week_start
    FROM all_deployments
    CROSS JOIN tz
),
in_window AS (
    -- Only deployments whose day 90 falls inside the 8-week data window count
    -- toward a weekly denominator.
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

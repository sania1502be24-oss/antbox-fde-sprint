-- Week-on-week move diagnostics: flag any account-week where the ratio moved by
-- more than 5 points (0.05) versus the previous week, so the FDE can investigate
-- and write a one-line "why it moved" note per contracts.md P0-B.

-- ALPHA
WITH a AS (
    SELECT week_start, met_ratio
    FROM alpha_met_weekly
    WHERE met_ratio IS NOT NULL
)
SELECT
    'ALPHA' AS account,
    to_char(cur.week_start, 'IYYY-IW') AS week,
    round(cur.met_ratio, 3) AS ratio,
    round(prev.met_ratio, 3) AS prev_ratio,
    round((cur.met_ratio - prev.met_ratio), 3) AS move
FROM a cur
JOIN a prev ON prev.week_start = cur.week_start - interval '7 days'
WHERE abs(cur.met_ratio - prev.met_ratio) > 0.05
ORDER BY cur.week_start;

-- BETA
WITH b AS (
    SELECT week_start, retention_ratio
    FROM beta_retained_weekly
    WHERE retention_ratio IS NOT NULL
)
SELECT
    'BETA' AS account,
    to_char(cur.week_start, 'IYYY-IW') AS week,
    round(cur.retention_ratio, 3) AS ratio,
    round(prev.retention_ratio, 3) AS prev_ratio,
    round((cur.retention_ratio - prev.retention_ratio), 3) AS move
FROM b cur
JOIN b prev ON prev.week_start = cur.week_start - interval '7 days'
WHERE abs(cur.retention_ratio - prev.retention_ratio) > 0.05
ORDER BY cur.week_start;

-- GAMMA
WITH g AS (
    SELECT week_start, no_show_ratio
    FROM gamma_no_show_weekly
    WHERE no_show_ratio IS NOT NULL
)
SELECT
    'GAMMA' AS account,
    to_char(cur.week_start, 'IYYY-IW') AS week,
    round(cur.no_show_ratio, 3) AS ratio,
    round(prev.no_show_ratio, 3) AS prev_ratio,
    round((cur.no_show_ratio - prev.no_show_ratio), 3) AS move
FROM g cur
JOIN g prev ON prev.week_start = cur.week_start - interval '7 days'
WHERE abs(cur.no_show_ratio - prev.no_show_ratio) > 0.05
ORDER BY cur.week_start;

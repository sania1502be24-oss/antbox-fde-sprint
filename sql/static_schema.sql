-- Static reference tables (loaded from requirements.csv and deployments.csv by
-- scripts/load_static.py). These are reference data, not pipeline events.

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

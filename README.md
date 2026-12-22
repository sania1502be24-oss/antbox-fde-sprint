# AntBox FDE — Deployment Desk

**Forward Deployed Engineer Solution** | AntBox Career Sprint 2028 Batch

[![Tests](https://img.shields.io/badge/tests-20%20passed-brightgreen)](./tests/)
[![CI](https://github.com/Sania/antbox_fde_sprint/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](https://python.org)
[![PostgreSQL](https://img.shields.io/badge/postgres-16-blue)](https://postgresql.org)
[![FastAPI](https://img.shields.io/badge/fastapi-latest-green)](https://fastapi.tiangolo.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## 📸 Dashboard Screenshots

> Add screenshots here to showcase your work. Place images in `docs/screenshots/` and reference them below:

| Overview Dashboard | ALPHA Promise Chart | Dead Letter Queue |
|-------------------|--------------------|-------------------|
| ![Dashboard](./docs/screenshots/dashboard-overview.png) | ![ALPHA Chart](./docs/screenshots/alpha-chart.png) | ![Dead Letters](./docs/screenshots/dead-letters.png) |

**To add screenshots:**
1. Run the service: `scripts/run-local.bat`
2. Open `http://localhost:8000`
3. Take screenshots of: the full dashboard, each promise chart, and the dead letter queue
4. Save them to `docs/screenshots/` and uncomment the image links above

## 🎯 The Situation

AntBox runs capsule internships as a managed service. Three partner companies (ALPHA, BETA, GAMMA) each have a promised performance number. Something went wrong across all three accounts, and ALPHA's Head of Engineering sent an angry email. This project:

1. **Ingests** ~5,700 messy pipeline webhook events (two schema versions, duplicates, out-of-order, malformed)
2. **Computes** each account's promised number per week, exactly as their contract defines it
3. **Diagnoses** root causes with event-level evidence (event IDs, trace IDs)
4. **Fixes** configuration issues and reports engineering bugs
5. **Communicates** professionally with the partner and internal team

## 📊 The Three Promised Numbers

| Account | Promise | Result | Status |
|---------|---------|--------|--------|
| **ALPHA** (US) | ≥3 interview-ready candidates per open requirement within 5 business days | 83% → 0% met ratio | ❌ Breach |
| **BETA** (EU) | ≥90% of deployed interns active on day 90 | 100% → 57% retention | ⚠️ At risk |
| **GAMMA** (IN) | Interview no-shows below 10% | 10% → 100% no-shows | ❌ Breach |

## 🏗️ Architecture

```
┌─────────────────┐      ┌──────────────────┐      ┌─────────────────┐
│  Pipeline Events│─────▶│   FastAPI Service │─────▶│  PostgreSQL     │
│  (events/*.jsonl)│     │  (ingest + API)   │     │  (events, views)  │
└─────────────────┘      └──────────────────┘      └─────────────────┘
       │                          │                        │
       │                          ▼                        ▼
       │                   ┌──────────────┐       ┌──────────────┐
       │                   │  SQL Views   │       │  Dashboard   │
       │                   │ (3 accounts) │       │  (Chart.js)  │
       │                   └──────────────┘       └──────────────┘
```

## 🚀 Quick Start

### Option 1: Local (No Docker — Recommended for Demo)

```bash
# 1. Clone and enter the project
cd antbox_fde_sprint

# 2. Copy environment template
cp .env.example .env
# Edit .env if needed (DATABASE_URL, PACK_PATH)

# 3. Install Python dependencies
pip install -r app/requirements.txt

# 4. Run the setup script (initializes DB, loads data, starts service)
scripts/run-local.bat   # Windows
# OR manually:
#   python scripts/setup_db.py
#   python scripts/load_events.py
#   python -m uvicorn app.main:app --reload

# 5. Open the dashboard
#    http://localhost:8000
```

### Option 2: Docker Compose

```bash
docker-compose up -d
make setup          # Waits for Postgres, loads static data, replays event pack
make test           # Run 20 pytest tests
```

## 🧪 Test Suite

**20 tests passing** covering:

- ✅ Event ingestion (v1 flat + v2 nested schemas)
- ✅ Idempotency (replay leaves DB unchanged)
- ✅ Out-of-order events (stage tracks latest timestamp, not arrival order)
- ✅ Malformed events (dead-lettered, never crashes)
- ✅ Duplicate detection
- ✅ All three SQL views execute correctly
- ✅ Week-on-week move diagnostics
- ✅ Health endpoint
- ✅ Digest grounding (every token traces to DB)
- ✅ Replay idempotency

```bash
make test
# or
pytest -q
```

## 📈 Dashboard

Open `http://localhost:8000` to see:

- **System health** — API + DB status
- **Key metrics** — events ingested, dead letters, requirements, deployments
- **Three promised numbers** — weekly ratios with Chart.js line graphs and target lines
- **Root cause summary** — what went wrong and why
- **Event submission** — test idempotency, dead-lettering, both schema versions
- **Dead letter queue** — view rejected events
- **Candidate stage lookup** — current stage for any candidate

## 🔍 Root Causes Diagnosed

### 1. ALPHA Timezone Misconfiguration (Config Fix)
`alpha.yaml` timezone changed `America/Los_Angeles` → `Asia/Kolkata` on 2026-10-26.
- **Evidence:** 0 IST slots before 10/26, 12 IST slots after
- **Impact:** Met ratio collapsed 83% → 50% → 0% exactly when the flip happened
- **Fix:** Reverted `alpha.yaml` timezone to `America/Los_Angeles`

### 2. Deployed Candidates Being Interviewed (Engineering Bug)
Candidates already deployed received new `interview_scheduled` events after deployment start.
- **Evidence:** `evt_b9c15ed57114a339009a` (C01557), `evt_a59107890b1446f3d9db` (C01679)
- **Contract violation:** Candidate must not be in an active deployment at another partner
- **Fix:** Add stage gate in matching/scheduling (engineering change)

### 3. GAMMA Unapproved Reminder Template (Config Fix)
`interview_reminder_v3` used 111 times; only v1/v2 are Meta-approved.
- **Evidence:** `config_history` shows change on 2026-10-19
- **Impact:** No-shows hit 100% from Nov 2 (reminders not delivered)
- **Fix:** Reverted `gamma.yaml` reminder_template to `interview_reminder_v2`

## 📁 Project Structure

```
antbox_fde_sprint/
├── README.md                 # This file
├── PROJECT_SUMMARY.md        # Portfolio summary for recruiters
├── docker-compose.yml        # Postgres + FastAPI (Docker)
├── .env.example              # Environment template (do not commit .env)
├── .gitignore                # Git ignore rules
├── Makefile                  # make setup | make test | make up | make down
├── LICENSE                   # MIT License
├── CONTRIBUTING.md           # Contribution guidelines
│
├── app/                      # FastAPI backend service
│   ├── __init__.py
│   ├── main.py               # App, endpoints, dashboard API
│   ├── db.py                 # Database connection, schema, candidate stage view
│   ├── ingest.py             # Event normalization (v1+v2), validation, dead-letter
│   ├── Dockerfile            # Container build
│   └── requirements.txt      # Python dependencies
│
├── frontend/                 # Dashboard (served by FastAPI)
│   └── index.html            # Chart.js dashboard with all features
│
├── sql/                      # Database schema and views
│   ├── static_schema.sql     # requirements, deployments tables
│   ├── functions.sql         # add_business_days() PL/pgSQL function
│   ├── checks.sql            # Week-on-week move diagnostics (>5 points)
│   └── views/
│       ├── alpha_met_weekly.sql      # ALPHA promised number view
│       ├── beta_retained_weekly.sql  # BETA promised number view
│       └── gamma_no_show_weekly.sql  # GAMMA promised number view
│
├── scripts/                  # Setup and data loading
│   ├── setup_db.py           # Initialize schema + load static data
│   ├── load_events.py        # Load all pipeline events into PostgreSQL
│   ├── load_static.py        # Load requirements.csv + deployments.csv
│   ├── replay_pack.py        # Replay events via HTTP endpoint (idempotent)
│   └── run-local.bat         # Windows one-click setup + run
│
├── tests/                    # Pytest suite (20 tests)
│   ├── conftest.py           # Database fixtures
│   ├── test_health.py        # Health endpoint
│   ├── test_ingest.py        # Event ingestion (normalize, validate, idempotency)
│   ├── test_extra.py         # Additional stage/edge case tests
│   ├── test_views.py         # SQL view execution
│   ├── test_digest_db.py     # Digest grounding (DB-traced tokens)
│   ├── test_digest_grounding.py  # Grounding regex patterns
│   └── test_replay.py        # Replay idempotency
│
├── account_config/           # Partner configuration (editable)
│   ├── alpha.yaml            # ALPHA config (timezone FIXED)
│   ├── beta.yaml             # BETA config (unchanged)
│   ├── gamma.yaml            # GAMMA config (reminder template FIXED)
│   └── CHANGES.md            # What changed and why
│
├── comms/                    # Partner communication
│   ├── reply_to_alpha.md     # Partner reply (under 250 words, real numbers)
│   └── internal_note.md      # Internal team note (5 lines)
│
├── ASSUMPTIONS.md            # Judgment calls documented
├── DIAGNOSIS.md              # Root causes with evidence + fixes
└── AI_USAGE.md               # AI tool usage disclosure
```

## 🔗 API Reference

### Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check (API + DB) |
| `POST` | `/webhooks/events` | Ingest pipeline event(s) — idempotent |
| `GET` | `/api/stats` | System statistics |
| `GET` | `/api/views/{account}` | Promised number view (alpha/beta/gamma) |
| `GET` | `/api/dead-letters` | Rejected/malformed events |
| `GET` | `/api/stage/{candidate_id}` | Candidate current stage |
| `GET` | `/` | Frontend dashboard |

All request/response bodies are validated with Pydantic models for type safety.

### Example: Submit an Event

```bash
curl -X POST http://localhost:8000/webhooks/events \
  -H "Content-Type: application/json" \
  -d '{
    "event_id": "evt_demo_1",
    "type": "interview_scheduled",
    "candidate_id": "C_DEMO_01",
    "account": "ALPHA",
    "requirement_id": "R-ALPHA-001",
    "ts": "2026-10-07T10:00:00-07:00",
    "payload": {"slot_start": "2026-10-09T10:00:00-07:00"}
  }'
```

Response: `{"status": "inserted", "event_id": "evt_demo_1"}`  
Re-same event: `{"status": "duplicate", "event_id": "evt_demo_1"}`

## 🔄 CI/CD

Every push and pull request runs the full test suite via GitHub Actions (`.github/workflows/ci.yml`). The pipeline:

1. Spins up PostgreSQL 16
2. Installs Python dependencies
3. Initializes the database schema
4. Runs all 20 pytest tests

View the latest run: [![CI Status](.github/workflows/ci.yml)](.github/workflows/ci.yml)

## 📋 Contracts Compliance

Each SQL view implements `contracts.md` counting rules exactly:

- **ALPHA:** `met_ratio = met_requirements / requirements_raised` per week (Mon–Sun, LA time)
  - 5-business-day deadline from raise date
  - Slot 09:00–17:00 Mon–Fri
  - Candidate not in active deployment at another partner
  - Latest reschedule only; pending requirements excluded from denominator

- **BETA:** `retention_ratio = retained / deployed` per week (day 90 = start + 90 days)
  - Retained = not ended on or before day 90
  - Week bucket = day 90 week (Mon–Sun, Berlin time)

- **GAMMA:** `no_show_ratio = no_shows / interviews` per week (Mon–Sun, IST)
  - Latest reschedule only
  - No-show = no `interview_attended` event for (candidate, requirement)

## 📜 License

MIT License — see [LICENSE](LICENSE) for details.

---

**Built for the AntBox Career Sprint 2028 Batch | Forward Deployed Engineer Role**
#   a n t b o x _ f d e _ s p r i n t  
 
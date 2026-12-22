# AntBox FDE — Deployment Desk

**Forward Deployed Engineer Solution** | AntBox Career Sprint 2028 Batch

[![Tests](https://img.shields.io/badge/tests-20%20passed-brightgreen)](./tests/)
[![CI](https://github.com/sania1502be24-oss/antbox-fde-sprint/actions/workflows/ci.yml/badge.svg)](https://github.com/sania1502be24-oss/antbox-fde-sprint/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](https://python.org)
[![PostgreSQL](https://img.shields.io/badge/postgres-16-blue)](https://postgresql.org)
[![FastAPI](https://img.shields.io/badge/fastapi-latest-green)](https://fastapi.tiangolo.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## 🚀 Live Demo

**Dashboard:** https://antbox-fde-sprint.onrender.com  
**Health Check:** https://antbox-fde-sprint.onrender.com/health  
**API Stats:** https://antbox-fde-sprint.onrender.com/api/stats  
**GitHub Repo:** https://github.com/sania1502be24-oss/antbox-fde-sprint

---

## 📊 Project Overview

AntBox runs capsule internships as a managed service. Three partner companies (ALPHA, BETA, GAMMA) each have a promised performance number. Something went wrong across all three accounts, and ALPHA's Head of Engineering sent an angry email. This project:

- **Ingests** ~5,700 messy pipeline webhook events (two schema versions, duplicates, out-of-order, malformed)
- **Computes** each account's promised number per week, exactly as their contract defines it
- **Diagnoses** root causes with event-level evidence (event IDs, trace IDs)
- **Fixes** configuration issues and reports engineering bugs
- **Communicates** professionally with the partner and internal team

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

---

## ☁️ Deploy on Render (Free Tier)

1. Push your code to GitHub
2. Go to **https://render.com** and sign up with GitHub
3. Click **"New +" → "Web Service"**
4. Select your repo: `sania1502be24-oss/antbox-fde-sprint`
5. Configure:
   - **Name:** `antbox-fde`
   - **Environment:** `Python 3`
   - **Build Command:** `pip install -r app/requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Instance Type:** Free
6. Add **PostgreSQL Database:**
   - **Name:** `antbox-db`
   - **Database:** `antbox`
   - **User:** `antbox`
   - **Plan:** Free
7. Add Environment Variable: `PACK_PATH` = `/opt/render/project/src/antbox_fde_pack`
8. Click **"Deploy Web Service"**

Your live URL will be: `https://antbox-fde-sprint.onrender.com`

---

## 📸 Project Features

| Feature | Description |
|---------|-------------|
| 📊 **Dashboard** | Live Chart.js graphs showing all 3 promised numbers |
| 🔄 **Event Pipeline** | Idempotent webhook ingestion (v1 + v2 schemas) |
| 🔍 **Root Cause Analysis** | 3 causes diagnosed with event IDs |
| 📧 **Partner Comms** | ALPHA reply + internal note |
| 🧪 **Test Suite** | 20 pytest tests covering all paths |
| 🐳 **Docker Ready** | One-command deployment |

---

## 📊 The Three Promised Numbers

| Account | Promise | Result | Status |
|---------|---------|--------|--------|
| **ALPHA** (US) | ≥3 interview-ready candidates per open requirement within 5 business days | 83% → 0% met ratio | ❌ Breach |
| **BETA** (EU) | ≥90% of deployed interns active on day 90 | 100% → 57% retention | ⚠️ At risk |
| **GAMMA** (IN) | Interview no-shows below 10% | 10% → 100% no-shows | ❌ Breach |

---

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

---

## 🔍 Root Causes Diagnosed

| # | Cause | Account | Fix Type | Evidence |
|---|-------|---------|----------|----------|
| 1 | Timezone flipped LA→Kolkata (10/26) | ALPHA | Config (YAML) | 12 IST slots after vs 0 before |
| 2 | Deployed candidates re-interviewed | ALPHA/GAMMA | Engineering | `evt_b9c15ed57114a339009a`, `evt_a59107890b1446f3d9db` |
| 3 | Unapproved WhatsApp template v3 (111 uses) | GAMMA | Config (YAML) | Only v1/v2 Meta-approved |

---

## 🔗 API Reference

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

---

## 🔄 CI/CD

Every push and pull request runs the full test suite via GitHub Actions (`.github/workflows/ci.yml`). The pipeline:

1. Spins up PostgreSQL 16
2. Installs Python dependencies
3. Initializes the database schema
4. Runs all 20 pytest tests

---

## 📋 Contracts Compliance

Each SQL view implements `contracts.md` counting rules exactly:

- **ALPHA:** `met_ratio = met_requirements / requirements_raised` per week (Mon–Sun, LA time)
- **BETA:** `retention_ratio = retained / deployed` per week (day 90 = start + 90 days)
- **GAMMA:** `no_show_ratio = no_shows / interviews` per week (Mon–Sun, IST)

---

## 🧠 Key Technical Decisions

| Decision | Rationale |
|----------|-----------|
| **FastAPI** | Fast, automatic OpenAPI docs, Pydantic validation |
| **PostgreSQL** | Relational integrity for events + requirements |
| **SQL Views** | Each promised number computed in pure SQL (auditable) |
| **Idempotency** | `event_id` as PK — replay-safe by design |
| **Dead Letter Queue** | Malformed events rejected with reasons, never silently dropped |
| **Pydantic Models** | Type-safe API validation at the boundary |

---

## ✅ Submission Checklist

- [x] 20 pytest tests passing
- [x] Three SQL views computing promised numbers
- [x] Frontend dashboard with Chart.js
- [x] Root cause diagnosis with event IDs
- [x] Partner reply under 250 words
- [x] GitHub Actions CI/CD
- [x] Docker Compose deployment
- [x] MIT License

---

## 📮 Quick Test Commands

```bash
# Health check
curl https://antbox-fde-sprint.onrender.com/health

# View all stats
curl https://antbox-fde-sprint.onrender.com/api/stats

# ALPHA weekly met ratio
curl https://antbox-fde-sprint.onrender.com/api/views/alpha

# BETA weekly retention
curl https://antbox-fde-sprint.onrender.com/api/views/beta

# GAMMA weekly no-show ratio
curl https://antbox-fde-sprint.onrender.com/api/views/gamma

# Dead letter queue
curl https://antbox-fde-sprint.onrender.com/api/dead-letters
```

---

---

**Built by:** Sania  
**Role:** Forward Deployed Engineer  
**Batch:** 2028  
**Company:** AntBox  
**Repo:** https://github.com/sania1502be24-oss/antbox-fde-sprint  
**Live Demo:** https://antbox-fde-sprint.onrender.com
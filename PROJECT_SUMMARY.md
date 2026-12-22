# AntBox FDE — Project Summary

## One-Page Portfolio Overview

**Role:** Forward Deployed Engineer (FDE) — AntBox Career Sprint 2028 Batch  
**Task:** Own three partner accounts, deliver on three promised numbers, diagnose root causes, fix them, communicate with partners.

---

## What I Built

A complete event ingestion and analytics platform that processes ~5,700 pipeline webhook events, computes each partner's contractual SLA per week, and surfaces root causes with event-level evidence.

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **Event Service** | FastAPI + PostgreSQL | Idempotent webhook ingestion, two schema versions, dead-letter queue |
| **Analytics** | SQL (PL/pgSQL views) | Three promised numbers per week, exactly per contract |
| **Dashboard** | HTML + Chart.js (served by FastAPI) | Live visualization of all three accounts + root causes |
| **Testing** | pytest (20 tests) | Ingestion, idempotency, views, grounding, health |

---

## The Problem

Three partner accounts were missing their contractual promises:

| Account | Promise | What Happened |
|---------|---------|---------------|
| **ALPHA** | ≥3 interview-ready candidates per requirement within 5 business days | Met ratio collapsed 83% → 0% |
| **BETA** | ≥90% of deployed interns active on day 90 | Retention dipped to 57% |
| **GAMMA** | Interview no-shows below 10% | No-shows hit 100% from Nov 2 |

---

## Root Causes (with Evidence)

| # | Cause | Account | Fix Type | Evidence |
|---|-------|---------|----------|----------|
| 1 | Timezone flipped LA→Kolkata on 10/26 | ALPHA | Config (YAML) | 12 IST slots after vs 0 before; config_history entry |
| 2 | Deployed candidates re-interviewed | ALPHA/GAMMA | Engineering | `evt_b9c15ed57114a339009a`, `evt_a59107890b1446f3d9db` |
| 3 | Unapproved WhatsApp template v3 (111 uses) | GAMMA | Config (YAML) | Only v1/v2 Meta-approved; config_history entry |

---

## Technical Highlights

- **Idempotent ingestion:** Replaying the entire pack any number of times leaves the DB unchanged
- **Two schema versions:** Handles flat v1 and nested v2 (dot-notation event types, epoch-ms timestamps)
- **Out-of-order safety:** Candidate stage tracks latest event timestamp, not arrival order
- **Dead-letter queue:** Malformed events are rejected with reasons, never silently dropped
- **Contract-compliant SQL:** Each view implements `contracts.md` counting rules exactly
- **Dashboard grounding:** Every number/date/ID in the dashboard traces to a database row

---

## Demo

1. `cp .env.example .env`
2. `pip install -r app/requirements.txt`
3. `python scripts/setup_db.py && python scripts/load_events.py`
4. `python -m uvicorn app.main:app --reload`
5. Open `http://localhost:8000`

**Tests:** `pytest -q` → **20 passed**

---

## What Sets This Apart

- **Root-cause depth:** Not just "numbers are down" — found the exact config change (timezone flip), the engineering bug (deployed candidates re-interviewed), and the compliance issue (unapproved template), each with event IDs
- **Actionable output:** Configuration fixes ready to deploy, plus a bug report reproducible in 10 minutes
- **Partner-ready communication:** Under-250-word email to ALPHA's Head of Engineering with real numbers, plus internal team note
- **Production mindset:** Idempotency, dead-lettering, schema versioning, test coverage, environment separation

---

**Built by:** Sania  
**Role:** Forward Deployed Engineer  
**Batch:** 2028  
**Company:** AntBox

"""FastAPI service: health check, event webhook, and API endpoints for the frontend dashboard."""

import json
import logging
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, validator
import psycopg2
from psycopg2.extras import RealDictCursor

from db import get_conn, init_db, event_already_processed, mark_processed
from ingest import normalize, validate, insert_event, dead_letter

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("antbox")

app = FastAPI(title="AntBox FDE Event Service", version="1.0.0")


# ---------------------------------------------------------------------------
# Pydantic models for request/response validation
# ---------------------------------------------------------------------------

class EventPayload(BaseModel):
    """Incoming pipeline webhook event payload."""
    event_id: Optional[str] = Field(None, description="Unique event identifier")
    type: str = Field(..., description="Event type (e.g. interview_scheduled)")
    candidate_id: Optional[str] = Field(None, description="Candidate identifier")
    account: Optional[str] = Field(None, description="Partner account (ALPHA/BETA/GAMMA)")
    requirement_id: Optional[str] = Field(None, description="Requirement identifier")
    ts: Optional[str] = Field(None, description="ISO-8601 timestamp")
    payload: Dict[str, Any] = Field(default_factory=dict, description="Event-specific payload")

    class Config:
        extra = "allow"  # Allow v2 nested schema fields


class EventResponse(BaseModel):
    """Response for a single event ingestion."""
    status: str = Field(..., description="inserted | duplicate | dead_lettered")
    event_id: Optional[str] = Field(None, description="Event identifier")
    reason: Optional[str] = Field(None, description="Rejection reason if dead_lettered")


class HealthResponse(BaseModel):
    status: str = Field(..., description="ok | unhealthy")


class StatsResponse(BaseModel):
    events: int
    dead_letters: int
    processed: int
    requirements: int
    deployments: int
    end_of_data: Optional[str]
    event_types: Dict[str, int]


@app.on_event("startup")
def _startup():
    init_db()
    log.info("Database schema initialized.")


@app.get("/health", response_model=HealthResponse)
def health():
    """Liveness / readiness endpoint."""
    try:
        conn = get_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
        conn.close()
        return {"status": "ok"}
    except Exception as exc:
        log.exception("Health check failed")
        return JSONResponse(status_code=503, content={"status": "unhealthy", "error": str(exc)})


def _parse_body(raw: bytes):
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=f"invalid JSON: {exc}")


def _process_one(conn, raw_event) -> dict:
    if not isinstance(raw_event, dict):
        dead_letter(conn, None, "event is not a JSON object", raw_event)
        conn.commit()
        return {"status": "dead_lettered", "reason": "event is not a JSON object"}

    normalized, reason = normalize(raw_event)
    if reason is not None:
        dead_letter(conn, raw_event.get("id") or raw_event.get("event_id"), reason, raw_event)
        conn.commit()
        return {"status": "dead_lettered", "reason": reason}

    eid = normalized["event_id"]

    if event_already_processed(conn, eid):
        conn.commit()
        return {"status": "duplicate", "event_id": eid}

    vr = validate(normalized)
    if vr is not None:
        dead_letter(conn, eid, vr, raw_event)
        conn.commit()
        return {"status": "dead_lettered", "reason": vr}

    inserted = insert_event(conn, normalized)
    mark_processed(conn, eid)
    conn.commit()
    return {"status": "inserted" if inserted else "duplicate", "event_id": eid}


@app.post("/webhooks/events", response_model=EventResponse)
async def webhooks_events(request: Request):
    """Receive pipeline webhook events. Accepts a single event or a list."""
    body = await request.body()
    raw = _parse_body(body)

    events_list: list = raw if isinstance(raw, list) else [raw]

    conn = get_conn()
    try:
        results = [_process_one(conn, ev) for ev in events_list]
    finally:
        conn.close()

    if isinstance(raw, list):
        return {"processed": len(events_list), "results": results}
    return results[0]


# ---------------------------------------------------------------------------
# Dashboard API endpoints (for the frontend)
# ---------------------------------------------------------------------------

@app.get("/api/stats")
def api_stats():
    """Overall database statistics for the dashboard."""
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM events")
            events = cur.fetchone()[0]
            cur.execute("SELECT count(*) FROM dead_letter_events")
            dead = cur.fetchone()[0]
            cur.execute("SELECT count(*) FROM processed_events")
            processed = cur.fetchone()[0]
            cur.execute("SELECT count(*) FROM requirements")
            requirements = cur.fetchone()[0]
            cur.execute("SELECT count(*) FROM deployments")
            deployments = cur.fetchone()[0]
            cur.execute("SELECT max(ts) FROM events")
            end_of_data = cur.fetchone()[0]
            cur.execute("SELECT type, count(*) FROM events GROUP BY type ORDER BY count(*) DESC")
            event_types = {r[0]: r[1] for r in cur.fetchall()}
    finally:
        conn.close()
    return {
        "events": events,
        "dead_letters": dead,
        "processed": processed,
        "requirements": requirements,
        "deployments": deployments,
        "end_of_data": end_of_data.isoformat() if end_of_data else None,
        "event_types": event_types,
    }


@app.get("/api/views/{account}")
def api_account_view(account: str):
    """Return the promised-number weekly view for an account (alpha/beta/gamma)."""
    view_map = {
        "alpha": "alpha_met_weekly",
        "beta": "beta_retained_weekly",
        "gamma": "gamma_no_show_weekly",
    }
    if account not in view_map:
        raise HTTPException(status_code=404, detail="unknown account")
    view = view_map[account]
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(f"SELECT * FROM {view} ORDER BY week_start")
            rows = [dict(r) for r in cur.fetchall()]
            # Convert dates/decimals to JSON-safe
            for r in rows:
                for k, v in r.items():
                    if hasattr(v, "isoformat"):
                        r[k] = v.isoformat()
                    elif hasattr(v, "__class__") and v.__class__.__name__ == "Decimal":
                        r[k] = float(v)
    finally:
        conn.close()
    return {"account": account.upper(), "view": view, "rows": rows}


@app.get("/api/dead-letters")
def api_dead_letters(limit: int = 50):
    """Recent dead-lettered events."""
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                "SELECT id, event_id, reason, raw, received_at FROM dead_letter_events "
                "ORDER BY received_at DESC LIMIT %s",
                (limit,),
            )
            rows = [dict(r) for r in cur.fetchall()]
            for r in rows:
                for k, v in r.items():
                    if hasattr(v, "isoformat"):
                        r[k] = v.isoformat()
    finally:
        conn.close()
    return {"dead_letters": rows}


@app.get("/api/stage/{candidate_id}")
def api_candidate_stage(candidate_id: str):
    """Current stage for a candidate."""
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                "SELECT * FROM candidate_current_stage WHERE candidate_id = %s",
                (candidate_id,),
            )
            row = cur.fetchone()
    finally:
        conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="candidate not found")
    d = dict(row)
    for k, v in d.items():
        if hasattr(v, "isoformat"):
            d[k] = v.isoformat()
    return d


# Serve the frontend
app.mount("/static", StaticFiles(directory="frontend/static"), name="static")


@app.get("/")
def frontend():
    return FileResponse("frontend/index.html")

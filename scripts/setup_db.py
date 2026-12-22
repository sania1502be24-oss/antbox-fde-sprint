"""Complete setup script: init DB, load static data, replay event pack."""
import os
import sys
import glob
import json

# Ensure the project root is on the path so `app` package is importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

import db

PACK_PATH = os.getenv("PACK_PATH", "C:/Users/Sania/AppData/Local/Temp/opencode/antbox_fde_pack/antbox_fde_pack")


def init_database():
    """Initialize schema, static tables, functions, and views."""
    print("Initializing database schema...")
    conn = db.get_conn()
    try:
        db.init_db(conn)
        with conn.cursor() as cur:
            cur.execute(open("sql/functions.sql").read())
            cur.execute(open("sql/static_schema.sql").read())
            cur.execute(open("sql/views/alpha_met_weekly.sql").read())
            cur.execute(open("sql/views/beta_retained_weekly.sql").read())
            cur.execute(open("sql/views/gamma_no_show_weekly.sql").read())
        conn.commit()
        print("  Schema initialized.")
    finally:
        conn.close()


def load_static_data():
    """Load requirements.csv and deployments.csv."""
    print("Loading static data...")
    conn = db.get_conn()
    try:
        import csv
        with conn, conn.cursor() as cur:
            cur.execute("TRUNCATE requirements RESTART IDENTITY")
            count = 0
            with open(os.path.join(PACK_PATH, "requirements.csv"), newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    cur.execute(
                        """INSERT INTO requirements
                            (requirement_id, account, role, headcount, min_cgpa, raised_at, status)
                         VALUES (%s,%s,%s,%s,%s,%s,%s)
                         ON CONFLICT (requirement_id) DO UPDATE
                         SET account=EXCLUDED.account, role=EXCLUDED.role,
                             headcount=EXCLUDED.headcount,
                             min_cgpa=EXCLUDED.min_cgpa,
                             raised_at=EXCLUDED.raised_at,
                             status=EXCLUDED.status""",
                        (
                            r["requirement_id"], r["account"], r.get("role") or None,
                            int(r["headcount"]) if r.get("headcount") else None,
                            float(r["min_cgpa"]) if r.get("min_cgpa") else None,
                            r["raised_at"], r.get("status") or None,
                        ),
                    )
                    count += 1
            print(f"  Loaded {count} requirements.")

            cur.execute("TRUNCATE deployments RESTART IDENTITY")
            count = 0
            with open(os.path.join(PACK_PATH, "deployments.csv"), newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    end = r.get("end_date") or None
                    cur.execute(
                        """INSERT INTO deployments
                            (deployment_id, candidate_id, account, role, start_date, end_date, sprint_score)
                         VALUES (%s,%s,%s,%s,%s,%s,%s)
                         ON CONFLICT (deployment_id) DO UPDATE
                         SET candidate_id=EXCLUDED.candidate_id, account=EXCLUDED.account,
                             role=EXCLUDED.role, start_date=EXCLUDED.start_date,
                             end_date=EXCLUDED.end_date, sprint_score=EXCLUDED.sprint_score""",
                        (
                            r["deployment_id"], r["candidate_id"], r["account"],
                            r.get("role") or None, r["start_date"], end,
                            int(r["sprint_score"]) if r.get("sprint_score") else None,
                        ),
                    )
                    count += 1
            print(f"  Loaded {count} deployments.")
    finally:
        conn.close()


def replay_events():
    """Replay all events through the HTTP API."""
    print("Replaying events through /webhooks/events...")
    base_url = "http://localhost:8000"
    client = httpx.Client(base_url=base_url, timeout=30.0)

    total = inserted = duplicate = dead_lettered = malformed = 0
    errors = []

    events_dir = os.path.join(PACK_PATH, "events")
    for path in sorted(glob.glob(os.path.join(events_dir, "*.jsonl"))):
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                total += 1
                try:
                    raw = json.loads(line)
                except json.JSONDecodeError:
                    # Dead-letter malformed line
                    try:
                        resp = client.post("/webhooks/events", json={"__malformed__": True})
                        if resp.status_code == 200:
                            dead_lettered += 1
                    except Exception as e:
                        errors.append((path, str(e)))
                    malformed += 1
                    continue

                try:
                    resp = client.post("/webhooks/events", json=raw)
                    resp.raise_for_status()
                    body = resp.json()
                    status = body.get("status") if isinstance(body, dict) else "unknown"
                    if status == "inserted":
                        inserted += 1
                    elif status == "duplicate":
                        duplicate += 1
                    elif status == "dead_lettered":
                        dead_lettered += 1
                except Exception as e:
                    errors.append((path, str(e)))

    client.close()

    print(f"  Total lines read: {total}")
    print(f"  Inserted: {inserted}")
    print(f"  Duplicates: {duplicate}")
    print(f"  Dead-lettered: {dead_lettered} ({malformed} malformed JSON)")
    print(f"  Errors: {len(errors)}")


def verify_counts():
    """Verify the database has data."""
    conn = db.get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM events")
            print(f"  Events in DB: {cur.fetchone()[0]}")
            cur.execute("SELECT count(*) FROM dead_letter_events")
            print(f"  Dead-lettered: {cur.fetchone()[0]}")
            cur.execute("SELECT count(*) FROM requirements")
            print(f"  Requirements: {cur.fetchone()[0]}")
            cur.execute("SELECT count(*) FROM deployments")
            print(f"  Deployments: {cur.fetchone()[0]}")
    finally:
        conn.close()


if __name__ == "__main__":
    init_database()
    load_static_data()
    # Note: replay_events requires the service to be running
    # Start the service first with: uvicorn app.main:app --reload
    print("\nSetup complete. Next steps:")
    print("  1. Start the service: uvicorn app.main:app --reload")
    print("  2. Replay events: python scripts/replay_pack.py")
    print("  3. Run tests: pytest -q")

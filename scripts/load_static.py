"""Load static reference data (requirements.csv, deployments.csv) into PostgreSQL.

This is reference data, not pipeline events, so it is loaded directly into the
database (not through the /webhooks/events endpoint, which is reserved for the
event replay in scripts/replay_pack.py).

Usage:
    python scripts/load_static.py [pack_dir]

Defaults:
    pack_dir = $PACK_PATH or ./antbox_fde_pack relative to repo root
"""

import csv
import os
import sys
from pathlib import Path

import psycopg2
from dotenv import load_dotenv

load_dotenv()
DSN = os.getenv("DATABASE_URL", "postgresql+psycopg2://antbox:antbox@localhost:5432/antbox").replace(
    "postgresql+psycopg2://", "postgresql://"
)
DEFAULT_PACK = os.getenv(
    "PACK_PATH",
    str(Path(__file__).resolve().parents[1] / "antbox_fde_pack"),
)


def get_conn():
    return psycopg2.connect(DSN)


def load_requirements(path):
    conn = get_conn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("TRUNCATE requirements RESTART IDENTITY")
            count = 0
            with open(path, newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    cur.execute(
                        """
                        INSERT INTO requirements
                            (requirement_id, account, role, headcount, min_cgpa, raised_at, status)
                        VALUES (%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT (requirement_id) DO UPDATE
                        SET account=EXCLUDED.account, role=EXCLUDED.role,
                            headcount=EXCLUDED.headcount,
                            min_cgpa=EXCLUDED.min_cgpa,
                            raised_at=EXCLUDED.raised_at,
                            status=EXCLUDED.status
                        """,
                        (
                            r["requirement_id"],
                            r["account"],
                            r.get("role") or None,
                            int(r["headcount"]) if r.get("headcount") else None,
                            float(r["min_cgpa"]) if r.get("min_cgpa") else None,
                            r["raised_at"],
                            r.get("status") or None,
                        ),
                    )
                    count += 1
        print(f"Loaded requirements: {count}")
    finally:
        conn.close()


def load_deployments(path):
    conn = get_conn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("TRUNCATE deployments RESTART IDENTITY")
            count = 0
            with open(path, newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    end = r.get("end_date") or None
                    cur.execute(
                        """
                        INSERT INTO deployments
                            (deployment_id, candidate_id, account, role,
                             start_date, end_date, sprint_score)
                        VALUES (%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT (deployment_id) DO UPDATE
                        SET candidate_id=EXCLUDED.candidate_id,
                            account=EXCLUDED.account,
                            role=EXCLUDED.role,
                            start_date=EXCLUDED.start_date,
                            end_date=EXCLUDED.end_date,
                            sprint_score=EXCLUDED.sprint_score
                        """,
                        (
                            r["deployment_id"],
                            r["candidate_id"],
                            r["account"],
                            r.get("role") or None,
                            r["start_date"],
                            end,
                            int(r["sprint_score"]) if r.get("sprint_score") else None,
                        ),
                    )
                    count += 1
        print(f"Loaded deployments: {count}")
    finally:
        conn.close()


def main(pack_dir=None):
    pack_dir = pack_dir or os.getenv("PACK_PATH") or str(
        Path(__file__).resolve().parents[1] / "antbox_fde_pack"
    )
    req_path = os.path.join(pack_dir, "requirements.csv")
    dep_path = os.path.join(pack_dir, "deployments.csv")
    if not os.path.exists(req_path) or not os.path.exists(dep_path):
        print(f"Pack not found at {pack_dir}. Set PACK_PATH or pass the pack dir.")
        sys.exit(1)
    load_requirements(req_path)
    load_deployments(dep_path)
    print("Static data loaded.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)

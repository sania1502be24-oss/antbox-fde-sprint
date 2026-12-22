"""Pytest configuration for the AntBox FDE service test suite.

Tests connect to a real PostgreSQL (the same DATABASE_URL the service uses,
via docker-compose). Each test runs inside a transaction that is rolled back
afterward, so tests are isolated and order-independent.

Run:   make test   (requires `docker-compose up -d` first)
"""

import os
import psycopg2
import pytest

from app import db

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql+psycopg2://antbox:antbox@localhost:5432/antbox"
).replace("postgresql+psycopg2://", "postgresql://")

SQL_FILES = [
    "sql/functions.sql",
    "sql/static_schema.sql",
    "sql/views/alpha_met_weekly.sql",
    "sql/views/beta_retained_weekly.sql",
    "sql/views/gamma_no_show_weekly.sql",
]


@pytest.fixture(scope="session")
def db_conn():
    """Session-wide connection; schema and views initialized once."""
    conn = psycopg2.connect(DATABASE_URL)
    db.init_db(conn)
    with conn.cursor() as cur:
        for path in SQL_FILES:
            cur.execute(open(path).read())
    conn.commit()
    yield conn
    conn.close()


@pytest.fixture
def conn(db_conn):
    """Per-test connection inside a rolled-back transaction."""
    db_conn.autocommit = False
    yield db_conn
    db_conn.rollback()
    db_conn.autocommit = True


@pytest.fixture
def cur(conn):
    with conn.cursor() as c:
        yield c

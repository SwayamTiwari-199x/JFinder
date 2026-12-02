from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    company         TEXT NOT NULL,
    title           TEXT NOT NULL,
    locations_json  TEXT NOT NULL DEFAULT '[]',
    remote          INTEGER NOT NULL DEFAULT 0,
    description     TEXT NOT NULL DEFAULT '',
    stipend_min     INTEGER,
    stipend_max     INTEGER,
    stipend_period  TEXT,
    apply_url       TEXT NOT NULL DEFAULT '',
    posted_at       TEXT,
    first_seen      TEXT NOT NULL,
    last_seen       TEXT NOT NULL,
    active          INTEGER NOT NULL DEFAULT 1,
    dedupe_key      TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS job_sources (
    job_id     INTEGER NOT NULL REFERENCES jobs(id),
    source     TEXT NOT NULL,
    source_id  TEXT NOT NULL,
    apply_url  TEXT NOT NULL DEFAULT '',
    last_seen  TEXT NOT NULL,
    PRIMARY KEY (source, source_id)
);

CREATE TABLE IF NOT EXISTS requirements (
    job_id             INTEGER PRIMARY KEY REFERENCES jobs(id),
    degree_types_json  TEXT NOT NULL DEFAULT '[]',
    min_year           INTEGER,
    max_year           INTEGER,
    grad_years_json    TEXT NOT NULL DEFAULT '[]',
    exp_years          INTEGER,
    skills_json        TEXT NOT NULL DEFAULT '[]',
    extracted_by       TEXT NOT NULL DEFAULT 'rules',
    content_hash       TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS profile (
    id               INTEGER PRIMARY KEY CHECK (id = 1),
    name             TEXT NOT NULL DEFAULT '',
    degree           TEXT NOT NULL DEFAULT '',
    specialisation   TEXT NOT NULL DEFAULT '',
    year_of_study    INTEGER,
    graduation_year  INTEGER,
    cities_json      TEXT NOT NULL DEFAULT '[]',
    remote_ok        INTEGER NOT NULL DEFAULT 1,
    skills_json      TEXT NOT NULL DEFAULT '[]',
    resume_hash      TEXT
);

CREATE TABLE IF NOT EXISTS saved (
    job_id  INTEGER PRIMARY KEY REFERENCES jobs(id),
    state   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at   TEXT NOT NULL,
    finished_at  TEXT,
    source       TEXT NOT NULL,
    fetched      INTEGER NOT NULL DEFAULT 0,
    inserted     INTEGER NOT NULL DEFAULT 0,
    updated      INTEGER NOT NULL DEFAULT 0,
    errors       INTEGER NOT NULL DEFAULT 0,
    reason       TEXT NOT NULL DEFAULT ''
);
"""


def connect(path: Path) -> sqlite3.Connection:
    # FastAPI runs sync routes and the refresh thread off the main thread; SQLite still
    # serialises writes itself, and the timeout covers a busy database.
    conn = sqlite3.connect(path, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    # Existing databases keep their old runs table; add the reason column in place.
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(runs)")}
    if "reason" not in columns:
        conn.execute("ALTER TABLE runs ADD COLUMN reason TEXT NOT NULL DEFAULT ''")
    req_columns = {row["name"] for row in conn.execute("PRAGMA table_info(requirements)")}
    if "content_hash" not in req_columns:
        conn.execute(
            "ALTER TABLE requirements ADD COLUMN content_hash TEXT NOT NULL DEFAULT ''"
        )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_requirements_content_hash"
        " ON requirements(content_hash)"
    )
    conn.commit()

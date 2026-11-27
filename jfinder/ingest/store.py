from __future__ import annotations

import json
import sqlite3
from datetime import datetime

from jfinder.extract.llm import extract_requirements
from jfinder.extract.skills import default_taxonomy
from jfinder.ingest.normalize import dedupe_key, normalize_city
from jfinder.models import RawJob, Requirements

# Employer-direct beats aggregator beats a hand-pasted link.
_RANK = {"workday": 3, "greenhouse": 3, "lever": 3, "adzuna": 2, "paste": 1}


def _rank(source: str) -> int:
    return _RANK.get(source, 0)


def insert_raw(
    conn: sqlite3.Connection, raw: RawJob, now: datetime, client=None
) -> int:
    stamp = now.isoformat()
    city = normalize_city(raw.locations[0]) if raw.locations else ""
    key = dedupe_key(raw.company, raw.title, city)

    row = conn.execute("select id from jobs where dedupe_key = ?", (key,)).fetchone()
    if row is None:
        cur = conn.execute(
            "insert into jobs (company, title, locations_json, remote, description, apply_url,"
            " posted_at, first_seen, last_seen, active, dedupe_key)"
            " values (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)",
            (
                raw.company,
                raw.title,
                json.dumps(raw.locations),
                int(raw.remote),
                raw.description,
                raw.apply_url,
                raw.posted_at.isoformat() if raw.posted_at else None,
                stamp,
                stamp,
                key,
            ),
        )
        job_id = int(cur.lastrowid)
    else:
        job_id = int(row["id"])
        best = conn.execute(
            "select source from job_sources where job_id = ?", (job_id,)
        ).fetchall()
        current_rank = max((_rank(r["source"]) for r in best), default=0)
        conn.execute(
            "update jobs set last_seen = ?, active = 1,"
            " description = case when description = '' then ? else description end,"
            " apply_url = case when ? > ? then ? else apply_url end"
            " where id = ?",
            (stamp, raw.description, _rank(raw.source), current_rank, raw.apply_url, job_id),
        )

    conn.execute(
        "insert into job_sources (job_id, source, source_id, apply_url, last_seen)"
        " values (?, ?, ?, ?, ?)"
        " on conflict(source, source_id) do update set"
        " job_id = excluded.job_id, apply_url = excluded.apply_url, last_seen = excluded.last_seen",
        (job_id, raw.source, raw.source_id, raw.apply_url, stamp),
    )
    # Requirements are written on every insert so no job can exist without them.
    save_requirements(
        conn,
        job_id,
        extract_requirements(f"{raw.title}\n{raw.description}", default_taxonomy(), client),
    )
    conn.commit()
    return job_id


def save_requirements(conn: sqlite3.Connection, job_id: int, req: Requirements) -> None:
    conn.execute(
        "insert into requirements (job_id, degree_types_json, grad_years_json, exp_years,"
        " skills_json, extracted_by) values (?, ?, ?, ?, ?, ?)"
        " on conflict(job_id) do update set degree_types_json = excluded.degree_types_json,"
        " grad_years_json = excluded.grad_years_json, exp_years = excluded.exp_years,"
        " skills_json = excluded.skills_json, extracted_by = excluded.extracted_by",
        (
            job_id,
            json.dumps(sorted(req.degree_types)),
            json.dumps(sorted(req.grad_years)),
            req.exp_years,
            json.dumps(sorted(req.skills)),
            req.extracted_by,
        ),
    )
    conn.execute(
        "update jobs set stipend_min = ?, stipend_max = ? where id = ?",
        (req.stipend_min, req.stipend_max, job_id),
    )
    conn.commit()


def load_requirements(conn: sqlite3.Connection, job_id: int) -> Requirements:
    row = conn.execute("select * from requirements where job_id = ?", (job_id,)).fetchone()
    if row is None:
        return Requirements(extracted_by="none")
    return Requirements(
        degree_types=set(json.loads(row["degree_types_json"])),
        grad_years=set(json.loads(row["grad_years_json"])),
        exp_years=row["exp_years"],
        skills=set(json.loads(row["skills_json"])),
        extracted_by=row["extracted_by"],
    )

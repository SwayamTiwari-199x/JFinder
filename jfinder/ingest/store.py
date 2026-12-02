from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Callable
from datetime import datetime

from jfinder.extract.llm import extract_requirements
from jfinder.extract.rules import extract
from jfinder.extract.skills import default_taxonomy
from jfinder.ingest.normalize import dedupe_key, normalize_city
from jfinder.llm.router import FreeTokensExhausted
from jfinder.models import RawJob, Requirements

# Employer-direct beats aggregator beats a hand-pasted link.
_RANK = {"workday": 3, "greenhouse": 3, "lever": 3, "adzuna": 2, "paste": 1}


def _rank(source: str) -> int:
    return _RANK.get(source, 0)


def _copy_requirements(conn: sqlite3.Connection, job_id: int, row: sqlite3.Row) -> None:
    columns = [name for name in row.keys() if name != "job_id"]
    names = ", ".join(columns)
    marks = ", ".join("?" for _ in columns)
    updates = ", ".join(f"{name} = excluded.{name}" for name in columns)
    conn.execute(
        f"insert into requirements (job_id, {names}) values (?, {marks})"
        f" on conflict(job_id) do update set {updates}",
        (job_id, *(row[name] for name in columns)),
    )


def insert_raw(
    conn: sqlite3.Connection,
    raw: RawJob,
    now: datetime,
    client=None,
    on_exhausted: Callable[[], None] | None = None,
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
    text = f"{raw.title}\n{raw.description}"
    content_hash = hashlib.sha256(text.encode()).hexdigest()
    shared = conn.execute(
        "select * from requirements where content_hash = ? and content_hash != '' limit 1",
        (content_hash,),
    ).fetchone()
    if shared is not None:
        _copy_requirements(conn, job_id, shared)
        rules = extract(text, {}, {})
        conn.execute(
            "update jobs set stipend_min = ?, stipend_max = ? where id = ?",
            (rules.stipend_min, rules.stipend_max, job_id),
        )
    else:
        try:
            req = extract_requirements(text, default_taxonomy(), client)
        except FreeTokensExhausted:
            if on_exhausted is not None:
                on_exhausted()
            req = extract_requirements(text, default_taxonomy(), None)
        save_requirements(conn, job_id, req, content_hash)
    conn.commit()
    return job_id


def save_requirements(
    conn: sqlite3.Connection, job_id: int, req: Requirements, content_hash: str = ""
) -> None:
    conn.execute(
        "insert into requirements (job_id, degree_types_json, grad_years_json, exp_years,"
        " skills_json, extracted_by, content_hash) values (?, ?, ?, ?, ?, ?, ?)"
        " on conflict(job_id) do update set degree_types_json = excluded.degree_types_json,"
        " grad_years_json = excluded.grad_years_json, exp_years = excluded.exp_years,"
        " skills_json = excluded.skills_json, extracted_by = excluded.extracted_by,"
        " content_hash = excluded.content_hash",
        (
            job_id,
            json.dumps(sorted(req.degree_types)),
            json.dumps(sorted(req.grad_years)),
            req.exp_years,
            json.dumps(sorted(req.skills)),
            req.extracted_by,
            content_hash,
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

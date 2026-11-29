from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timedelta

from jfinder.ingest.sources import Source, failure_reason
from jfinder.ingest.store import insert_raw

logger = logging.getLogger(__name__)


def deactivate_stale(conn: sqlite3.Connection, now: datetime, days: int = 14) -> int:
    cutoff = (now - timedelta(days=days)).isoformat()
    cur = conn.execute(
        "update jobs set active = case when last_seen >= ? then 1 else 0 end", (cutoff,)
    )
    conn.commit()
    return cur.rowcount


def refresh(
    conn: sqlite3.Connection, sources: list[Source], now: datetime, client=None
) -> dict[str, object]:
    stats: dict[str, object] = {
        "fetched": 0,
        "inserted": 0,
        "updated": 0,
        "errors": 0,
        "failures": [],
        "exhausted": False,
    }
    for source in sources:
        name = source.name
        before = conn.execute("select count(*) c from jobs").fetchone()["c"]
        try:
            raws = source.fetch()
            for raw in raws:
                insert_raw(
                    conn,
                    raw,
                    now,
                    client,
                    on_exhausted=lambda: stats.__setitem__("exhausted", True),
                )
        except Exception as exc:
            reason = failure_reason(exc)
            logger.warning("source %s failed: %s", name, reason)
            stats["errors"] += 1
            stats["failures"].append((name, reason))
            conn.rollback()
            conn.execute(
                "insert into runs (started_at, finished_at, source, errors, reason)"
                " values (?, ?, ?, 1, ?)",
                (now.isoformat(), now.isoformat(), name, reason),
            )
            conn.commit()
            continue

        after = conn.execute("select count(*) c from jobs").fetchone()["c"]
        inserted = after - before
        fetched = len(raws)
        stats["fetched"] += fetched
        stats["inserted"] += inserted
        stats["updated"] += fetched - inserted
        conn.execute(
            "insert into runs (started_at, finished_at, source, fetched, inserted, updated)"
            " values (?, ?, ?, ?, ?, ?)",
            (now.isoformat(), now.isoformat(), name, fetched, inserted, fetched - inserted),
        )
        conn.commit()

    deactivate_stale(conn, now)
    return stats

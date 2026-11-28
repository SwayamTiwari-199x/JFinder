from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timedelta

from jfinder.ingest.base import Adapter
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
    conn: sqlite3.Connection, adapters: list[Adapter], now: datetime, client=None
) -> dict[str, int]:
    stats = {"fetched": 0, "inserted": 0, "updated": 0, "errors": 0}
    for adapter in adapters:
        name = getattr(adapter, "__name__", "adapter")
        before = conn.execute("select count(*) c from jobs").fetchone()["c"]
        try:
            raws = adapter()
            for raw in raws:
                insert_raw(conn, raw, now, client)
        except Exception:
            logger.warning("source %s failed", name, exc_info=True)
            conn.rollback()
            stats["errors"] += 1
            conn.execute(
                "insert into runs (started_at, finished_at, source, errors) values (?, ?, ?, 1)",
                (now.isoformat(), now.isoformat(), name),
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

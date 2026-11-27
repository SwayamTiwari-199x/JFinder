from datetime import timedelta

from jfinder.ingest.runner import deactivate_stale, refresh
from jfinder.ingest.store import insert_raw
from jfinder.models import RawJob


def _raw(**kw) -> RawJob:
    base = dict(
        source="workday",
        source_id="w1",
        company="Acme",
        title="AI Intern",
        locations=["Mumbai"],
        apply_url="https://acme.com/1",
    )
    base.update(kw)
    return RawJob(**base)


def test_stale_deactivates_and_reactivates(conn, now):
    jid = insert_raw(conn, _raw(), now)
    deactivate_stale(conn, now + timedelta(days=15))
    assert conn.execute("select active from jobs where id = ?", (jid,)).fetchone()[0] == 0
    insert_raw(conn, _raw(), now + timedelta(days=16))
    assert conn.execute("select active from jobs where id = ?", (jid,)).fetchone()[0] == 1


def test_recent_job_stays_active(conn, now):
    jid = insert_raw(conn, _raw(), now)
    deactivate_stale(conn, now + timedelta(days=13))
    assert conn.execute("select active from jobs where id = ?", (jid,)).fetchone()[0] == 1


def test_refresh_counts_and_logs(conn, now):
    def first():
        return [_raw(), _raw(source_id="w2", title="Marketing Intern")]

    stats = refresh(conn, [first], now)
    assert stats == {"fetched": 2, "inserted": 2, "updated": 0, "errors": 0}
    run = conn.execute("select * from runs").fetchone()
    assert run["source"] == "first" and run["inserted"] == 2 and run["finished_at"]


def test_adapter_failure_is_logged_not_raised(conn, now):
    def boom():
        raise RuntimeError("404")

    stats = refresh(conn, [boom], now)
    assert stats["errors"] == 1
    assert conn.execute("select errors from runs").fetchone()["errors"] == 1


def test_refresh_deactivates_stale_jobs(conn, now):
    insert_raw(conn, _raw(), now)

    def nothing():
        return []

    refresh(conn, [nothing], now + timedelta(days=20))
    assert conn.execute("select active from jobs").fetchone()[0] == 0

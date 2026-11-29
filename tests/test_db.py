import sqlite3

from jfinder.db import connect, init_schema


def test_init_schema_is_idempotent(tmp_path):
    conn = connect(tmp_path / "t.db")
    init_schema(conn)
    init_schema(conn)
    tables = {r["name"] for r in conn.execute("select name from sqlite_master where type='table'")}
    assert {"jobs", "job_sources", "requirements", "profile", "saved", "runs"} <= tables


def test_init_schema_adds_reason_to_existing_runs_table(tmp_path):
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.execute(
        "create table runs ("
        "id integer primary key, started_at text not null, finished_at text,"
        " source text not null, fetched integer not null default 0,"
        " inserted integer not null default 0, updated integer not null default 0,"
        " errors integer not null default 0)"
    )
    old.commit()
    old.close()

    conn = connect(path)
    init_schema(conn)
    columns = {r["name"] for r in conn.execute("PRAGMA table_info(runs)")}
    assert "reason" in columns
    conn.execute("insert into runs (started_at, source, reason) values ('now', 'x', 'busy (429)')")
    assert conn.execute("select reason from runs").fetchone()["reason"] == "busy (429)"


def test_init_schema_adds_content_hash_to_existing_requirements_table(tmp_path):
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.execute(
        "create table requirements (job_id integer primary key, extracted_by text not null)"
    )
    old.commit()
    old.close()

    conn = connect(path)
    init_schema(conn)
    columns = {r["name"] for r in conn.execute("PRAGMA table_info(requirements)")}
    assert "content_hash" in columns


def test_saved_is_one_row_per_job(conn):
    conn.execute(
        "insert into jobs (company, title, first_seen, last_seen, dedupe_key) "
        "values ('A', 'Intern', '2026-11-27', '2026-11-27', 'a|intern|')"
    )
    job_id = conn.execute("select last_insert_rowid() as id").fetchone()["id"]
    conn.execute("insert into saved (job_id, state) values (?, 'saved')", (job_id,))
    conn.execute(
        "insert into saved (job_id, state) values (?, 'applied') "
        "on conflict(job_id) do update set state=excluded.state",
        (job_id,),
    )
    rows = conn.execute("select state from saved").fetchall()
    assert [r["state"] for r in rows] == ["applied"]

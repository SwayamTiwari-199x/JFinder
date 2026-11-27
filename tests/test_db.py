from jfinder.db import connect, init_schema


def test_init_schema_is_idempotent(tmp_path):
    conn = connect(tmp_path / "t.db")
    init_schema(conn)
    init_schema(conn)
    tables = {r["name"] for r in conn.execute("select name from sqlite_master where type='table'")}
    assert {"jobs", "job_sources", "requirements", "profile", "saved", "runs"} <= tables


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

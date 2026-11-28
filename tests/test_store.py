from datetime import timedelta

from jfinder.ingest.store import insert_raw, load_requirements, save_requirements
from jfinder.models import RawJob, Requirements


def _raw(**kw) -> RawJob:
    base = dict(
        source="workday",
        source_id="w1",
        company="Acme",
        title="AI Intern",
        locations=["Mumbai"],
        remote=False,
        description="Python, 2028 batch",
        apply_url="https://acme.com/1",
        posted_at=None,
    )
    base.update(kw)
    return RawJob(**base)


def test_cross_source_merges_and_prefers_employer(conn, now):
    a = insert_raw(conn, _raw(source="workday", apply_url="https://acme.com/1"), now)
    b = insert_raw(
        conn,
        _raw(source="adzuna", source_id="az1", apply_url="https://adzuna.com/x"),
        now,
    )
    assert a == b
    assert conn.execute("select count(*) c from job_sources").fetchone()["c"] == 2
    assert conn.execute("select apply_url from jobs where id = ?", (a,)).fetchone()[0] == "https://acme.com/1"


def test_paste_merges_into_existing_job(conn, now):
    first = insert_raw(conn, _raw(), now)
    second = insert_raw(
        conn,
        _raw(source="paste", source_id="p1", apply_url="https://acme.com/2"),
        now,
    )
    assert first == second
    assert conn.execute("select count(*) c from job_sources").fetchone()["c"] == 2


def test_same_source_id_updates_instead_of_duplicating(conn, now):
    insert_raw(conn, _raw(), now)
    insert_raw(conn, _raw(), now + timedelta(days=1))
    assert conn.execute("select count(*) c from job_sources").fetchone()["c"] == 1


def test_requirements_round_trip(conn, now):
    job_id = insert_raw(conn, _raw(), now)
    save_requirements(
        conn, job_id, Requirements(degree_types={"BVOC"}, grad_years={2028}, skills={"python"})
    )
    req = load_requirements(conn, job_id)
    assert req.degree_types == {"BVOC"} and req.grad_years == {2028} and req.skills == {"python"}


def test_missing_description_yields_unclear(conn, now):
    job_id = insert_raw(conn, _raw(description=""), now)
    assert load_requirements(conn, job_id).degree_types == set()

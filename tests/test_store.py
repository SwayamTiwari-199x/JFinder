from datetime import timedelta

from jfinder.ingest.store import insert_raw, load_requirements, save_requirements
from jfinder.llm.router import FreeTokensExhausted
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


def test_identical_text_in_two_jobs_reuses_requirements(conn, now):
    calls = []

    class Spy:
        enabled = True

        def complete_json(self, system, user):
            calls.append(user)
            return {"degree_types": ["ANY"], "grad_years": [2028]}

    insert_raw(conn, _raw(source_id="w1"), now, Spy())
    b = insert_raw(conn, _raw(source_id="w2", company="Other"), now, Spy())
    assert len(calls) == 1
    assert conn.execute(
        "select content_hash from requirements where job_id = ?", (b,)
    ).fetchone()[0] != ""


def test_reused_requirements_keep_stipend(conn, now):
    raw = _raw(description="Python, 2028 batch. Stipend Rs. 20,000/month")
    a = insert_raw(conn, raw, now)
    b = insert_raw(conn, _raw(source_id="w2", company="Other", description=raw.description), now)
    assert conn.execute("select stipend_min from jobs where id = ?", (a,)).fetchone()[0] == 20000
    assert conn.execute("select stipend_min from jobs where id = ?", (b,)).fetchone()[0] == 20000


def test_changed_description_extracts_again(conn, now):
    calls = []

    class Spy:
        enabled = True

        def complete_json(self, system, user):
            calls.append(user)
            return {"grad_years": [2028]}

    insert_raw(conn, _raw(description="Python"), now, Spy())
    insert_raw(conn, _raw(source_id="w2", description="Java"), now, Spy())
    assert len(calls) == 2


def test_exhaustion_keeps_job_with_rules_only_and_sets_flag(conn, now):
    class Out:
        enabled = True

        def complete_json(self, system, user):
            raise FreeTokensExhausted(FreeTokensExhausted.message)

    flags = []
    insert_raw(
        conn,
        _raw(description="Python, 2028 batch"),
        now,
        Out(),
        on_exhausted=lambda: flags.append(1),
    )
    assert conn.execute("select count(*) c from requirements").fetchone()["c"] == 1
    assert flags == [1]
    assert load_requirements(conn, 1).extracted_by == "rules"

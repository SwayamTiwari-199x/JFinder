def test_setup_get_renders(client):
    assert client.get("/setup").status_code == 200


def test_profile_saves(client, conn):
    r = client.post(
        "/profile",
        data={
            "name": "A",
            "degree": "BVOC",
            "specialisation": "AIDS",
            "year_of_study": "2",
            "graduation_year": "2028",
            "city": "Mumbai, Pune",
            "remote_ok": "on",
            "skills": "python, sql",
        },
    )
    assert r.status_code == 200
    row = conn.execute("select * from profile where id = 1").fetchone()
    assert row["degree"] == "BVOC" and row["graduation_year"] == 2028
    assert "pune" in row["cities_json"] and "python" in row["skills_json"]


def test_profile_rejects_bad_year(client, conn):
    r = client.post("/profile", data={"graduation_year": "abc", "year_of_study": "2"})
    assert r.status_code == 400
    assert conn.execute("select count(*) c from profile").fetchone()["c"] == 0


def test_results_grouped(client, seeded):
    html = client.get("/").text
    assert "Eligible" in html and "Worth a shot" in html and "Out of reach" in html
    assert "Data Science Intern" in html
    assert "Design Intern" in html


def test_flag_text_is_rendered(client, seeded):
    assert "B.Tech" in client.get("/").text


def test_saved_toggles(client, seeded, conn):
    client.post(f"/saved/{seeded['eligible']}", data={"state": "applied"})
    row = conn.execute("select state from saved where job_id = ?", (seeded["eligible"],)).fetchone()
    assert row["state"] == "applied"


def test_job_detail_has_apply_link(client, seeded):
    html = client.get(f"/job/{seeded['eligible']}").text
    assert "https://acme.example/Data-Science-Intern" in html


def test_paste_persists_and_redirects(client, conn):
    r = client.post(
        "/paste",
        data={
            "company": "X",
            "title": "AI Intern",
            "city": "Mumbai",
            "description": "Python, 2028 batch",
            "apply_url": "https://x.example/1",
        },
    )
    assert r.status_code == 200
    pasted = conn.execute("select count(*) c from job_sources where source = 'paste'").fetchone()
    assert pasted["c"] == 1
    assert conn.execute("select count(*) c from requirements").fetchone()["c"] == 1


def test_demo_writes_nothing(client, conn):
    before = conn.execute("select count(*) c from jobs").fetchone()["c"]
    r = client.get("/demo")
    assert r.status_code == 200
    assert conn.execute("select count(*) c from jobs").fetchone()["c"] == before


def test_refresh_returns_immediately(client):
    assert client.post("/refresh").status_code == 202


def test_home_redirects_without_profile(client):
    assert client.get("/").url.path == "/profile"


def test_dismissed_job_disappears_from_results(client, seeded):
    client.post(f"/saved/{seeded['eligible']}", data={"state": "dismissed"})
    assert "Data Science Intern" not in client.get("/").text


def test_resume_upload_without_text_layer_reports_error(client):
    r = client.post(
        "/profile/resume",
        files={"resume": ("cv.pdf", b"%PDF-1.4 scanned junk", "application/pdf")},
    )
    assert r.status_code == 200
    assert "text layer" in r.text


def test_resume_upload_requires_a_file(client):
    r = client.post("/profile/resume", data={})
    assert r.status_code == 200 and "Choose a PDF" in r.text


def test_setup_never_echoes_saved_key(client, tmp_path):
    from jfinder.config import Config, Service

    Config(services=[Service(id="groq", api_key="SUPERSECRETKEY")]).save(tmp_path / "config.toml")
    html = client.get("/setup").text
    assert "SUPERSECRETKEY" not in html
    assert 'value="SUPERSECRETKEY"' not in html
    assert "saved ····" in html


def test_setup_has_grouped_searchable_model_picker(client):
    html = client.get("/setup").text
    assert "<optgroup" in html and "Groq" in html and "free" in html and "paid" in html
    assert 'id="service-search"' in html and 'id="model-search"' in html


def test_check_key_hits_metadata_only(client, monkeypatch):
    class FakeAdapter:
        def __init__(self, *a, **k):
            pass

        def check_key(self):
            return "valid", "9 free requests left"

    monkeypatch.setattr("jfinder.app.adapter_for", lambda *a: FakeAdapter())
    r = client.post("/setup/service/check", data={"id": "groq"}, follow_redirects=False)
    assert r.status_code == 303
    assert "9 free requests left" in client.get("/setup").text


def test_exhaustion_banner_shows_after_refresh(client, seeded, monkeypatch):
    from types import SimpleNamespace

    import jfinder.app as app_module
    from jfinder.ingest.sources import Source
    from jfinder.llm.router import FreeTokensExhausted
    from jfinder.models import RawJob

    class OutClient:
        enabled = True

        def complete_json(self, system, user):
            raise FreeTokensExhausted(FreeTokensExhausted.message)

    def raws():
        return [
            RawJob(
                source="workday",
                source_id="x",
                company="A",
                title="T",
                description="Python, 2028 batch",
            )
        ]

    class InlineThread:
        def __init__(self, target, daemon=False):
            self.target = target

        def start(self):
            self.target()

    monkeypatch.setattr(app_module, "threading", SimpleNamespace(Thread=InlineThread))
    monkeypatch.setattr(app_module, "build_sources", lambda *a: [Source("workday", raws)])
    monkeypatch.setattr(app_module, "client", lambda: OutClient())

    assert client.post("/refresh").status_code == 202
    html = client.get("/").text
    assert "Free tokens have run out" in html
    assert "Last refresh:" in html


def test_settings_save_adzuna_keys(client, tmp_path):
    from jfinder.config import Config, Service

    Config(
        services=[Service(id="groq", api_key="KEEPME", selected_model="openai/gpt-oss-20b")]
    ).save(tmp_path / "config.toml")
    client.post("/setup/llm", data={"adzuna_app_id": "aid", "adzuna_app_key": "akey"})
    cfg = Config.load(tmp_path / "config.toml")
    assert cfg.adzuna_app_id == "aid" and cfg.adzuna_app_key == "akey"
    assert cfg.services[0].api_key == "KEEPME"


def test_adzuna_adapter_only_registers_with_both_keys(tmp_path):
    import httpx

    from jfinder.config import Config
    from jfinder.ingest.sources import build_sources

    companies = tmp_path / "companies.toml"
    companies.write_text('[[greenhouse]]\ntoken = "acme"\n', encoding="utf-8")

    with httpx.Client() as http:
        without = [s.name for s in build_sources(companies, Config(), http)]
        with_keys = [
            s.name
            for s in build_sources(
                companies, Config(adzuna_app_id="id", adzuna_app_key="key"), http
            )
        ]
    assert without == ["greenhouse:acme"]
    assert "adzuna" in with_keys


def test_failed_source_reason_is_shipped_to_the_pages_without_the_key(client, seeded, monkeypatch):
    import httpx

    import jfinder.app as app_module
    from jfinder.ingest.sources import Source

    def boom():
        request = httpx.Request("GET", "https://api.adzuna.com/jobs?app_key=SECRETKEY")
        raise httpx.HTTPStatusError(
            "SECRETKEY", request=request, response=httpx.Response(429, request=request)
        )

    class InlineThread:
        def __init__(self, target, daemon=False):
            self.target = target

        def start(self):
            self.target()

    from types import SimpleNamespace

    monkeypatch.setattr(app_module, "threading", SimpleNamespace(Thread=InlineThread))
    monkeypatch.setattr(app_module, "build_sources", lambda *args: [Source("adzuna", boom)])
    seen = {}
    real_refresh = app_module.refresh

    def capture(*args, **kwargs):
        seen["stats"] = real_refresh(*args, **kwargs)
        return seen["stats"]

    monkeypatch.setattr(app_module, "refresh", capture)

    assert client.post("/refresh").status_code == 202
    assert seen["stats"]["failures"] == [("adzuna", "busy (429)")]

    results = client.get("/").text
    settings = client.get("/setup").text
    assert "busy (429)" in results and "SECRETKEY" not in results
    assert "busy (429)" in settings and "SECRETKEY" not in settings

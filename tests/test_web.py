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


def test_settings_save_adzuna_keys(client, tmp_path):
    client.post(
        "/setup/llm",
        data={"provider": "groq", "api_key": "", "adzuna_app_id": "aid", "adzuna_app_key": "akey"},
    )
    from jfinder.config import Config

    cfg = Config.load(tmp_path / "config.toml")
    assert cfg.adzuna_app_id == "aid" and cfg.adzuna_app_key == "akey"


def test_adzuna_adapter_only_registers_with_both_keys(tmp_path):
    from jfinder.app import _build_adapters
    from jfinder.config import Config

    companies = tmp_path / "companies.toml"
    companies.write_text('[[greenhouse]]\ntoken = "acme"\n', encoding="utf-8")

    without = _build_adapters(companies, Config())
    assert [a.__name__ for a in without] == ["greenhouse:acme"]

    with_keys = _build_adapters(companies, Config(adzuna_app_id="id", adzuna_app_key="key"))
    assert "adzuna" in [a.__name__ for a in with_keys]

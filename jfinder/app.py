from __future__ import annotations

import json
import os
import threading
import uuid
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from jfinder.config import Config
from jfinder.db import connect, init_schema
from jfinder.extract.llm import LLMClient, parse_resume
from jfinder.extract.pdf import NoTextLayer, pdf_text
from jfinder.extract.rules import extract
from jfinder.extract.skills import default_taxonomy
from jfinder.ingest.normalize import normalize_city
from jfinder.ingest.runner import refresh
from jfinder.ingest.sources import build_sources
from jfinder.ingest.store import insert_raw, load_requirements
from jfinder.llm.adapters import LLMError, adapter_for
from jfinder.llm.router import FreeTokensExhausted, Router
from jfinder.match import evaluate
from jfinder.model_catalog import load_catalog, models_for
from jfinder.models import Flag, Job, Profile, RawJob, Requirements, Service

BASE = Path(__file__).parent
DEGREES = [
    ("ENGINEERING_UG", "B.Tech / B.E."),
    ("BSC", "B.Sc"),
    ("BVOC", "B.Voc"),
    ("BCA", "BCA"),
    ("MCA", "MCA"),
    ("MTECH", "M.Tech"),
    ("MSC", "M.Sc"),
    ("ANY", "Any degree"),
]
DEGREE_LABELS = {value: label for value, label in DEGREES}

_app_state = None


def config() -> Config:
    return Config.from_env(Config.load(_app_state.config_path), os.environ)


def client() -> LLMClient:
    cfg = config()
    extra_models = {
        sid: [row["id"] for row in rows]
        for sid, rows in _app_state.catalog_models.items()
    }
    router = Router(
        cfg.active_services(),
        catalog=load_catalog(),
        extra_models=extra_models,
        http=httpx.Client(timeout=60),
    )
    return LLMClient(cfg, router=router)


def _status_for(services: list[Service]) -> dict[str, dict[str, str]]:
    return {
        service.id: {
            "key": service.key_state or "not checked",
            "model": "available",
            "allowance": "tokens unknown",
        }
        for service in services
    }


def flag_text(flag: Flag) -> str:
    if flag.field == "degree":
        wanted = ", ".join(DEGREE_LABELS.get(d, d) for d in flag.posting_value.split(", "))
        mine = DEGREE_LABELS.get(flag.profile_value, flag.profile_value)
        return f"Wants {wanted}; you're {mine}"
    if flag.field == "grad_year":
        return f"Batch {flag.posting_value}; you graduate {flag.profile_value}"
    if flag.field == "experience":
        return f"Needs {flag.posting_value} experience; you have {flag.profile_value}"
    return "We couldn't read the requirements — check the posting"


def _int_or_none(value: str | None) -> int | None:
    try:
        return int(value) if value not in (None, "") else None
    except ValueError:
        return None


def _load_profile(conn) -> Profile:
    row = conn.execute("select * from profile where id = 1").fetchone()
    if row is None:
        return Profile()
    return Profile(
        name=row["name"],
        degree=row["degree"],
        specialisation=row["specialisation"],
        year_of_study=row["year_of_study"],
        graduation_year=row["graduation_year"],
        cities=json.loads(row["cities_json"]),
        remote_ok=bool(row["remote_ok"]),
        skills=set(json.loads(row["skills_json"])),
    )


def _save_profile(conn, p: Profile) -> None:
    conn.execute(
        "insert into profile (id, name, degree, specialisation, year_of_study, graduation_year,"
        " cities_json, remote_ok, skills_json) values (1, ?, ?, ?, ?, ?, ?, ?, ?)"
        " on conflict(id) do update set name=excluded.name, degree=excluded.degree,"
        " specialisation=excluded.specialisation, year_of_study=excluded.year_of_study,"
        " graduation_year=excluded.graduation_year, cities_json=excluded.cities_json,"
        " remote_ok=excluded.remote_ok, skills_json=excluded.skills_json",
        (
            p.name,
            p.degree,
            p.specialisation,
            p.year_of_study,
            p.graduation_year,
            json.dumps(p.cities),
            int(p.remote_ok),
            json.dumps(sorted(p.skills)),
        ),
    )
    conn.commit()


def _job_from_row(row) -> Job:
    return Job(
        id=row["id"],
        company=row["company"],
        title=row["title"],
        locations=json.loads(row["locations_json"]),
        remote=bool(row["remote"]),
        description=row["description"],
        apply_url=row["apply_url"],
        stipend_min=row["stipend_min"],
        stipend_max=row["stipend_max"],
        stipend_period=row["stipend_period"],
        active=bool(row["active"]),
    )


def _results(conn, profile: Profile) -> dict[str, list[tuple[Job, object]]]:
    groups: dict[str, list[tuple[Job, object]]] = {"eligible": [], "borderline": [], "far": []}
    for row in conn.execute(
        "select j.* from jobs j left join saved s on s.job_id = j.id"
        " where j.active = 1 and (s.state is null or s.state != 'dismissed')"
        " order by j.last_seen desc"
    ):
        job = _job_from_row(row)
        verdict = evaluate(job, load_requirements(conn, job.id), profile)
        bucket = "far" if verdict.location_status == "far" else verdict.eligibility
        if bucket == "unclear":
            bucket = "borderline"
        groups[bucket].append((job, verdict))
    for items in groups.values():
        items.sort(key=lambda pair: pair[1].score, reverse=True)
    return groups


def create_app(db_path: Path, config_path: Path, companies_path: Path | None = None) -> FastAPI:
    global _app_state
    app = FastAPI(title="JFinder", docs_url=None, redoc_url=None)
    templates = Jinja2Templates(directory=str(BASE / "templates"))
    templates.env.filters["flag_text"] = flag_text
    app.mount("/static", StaticFiles(directory=str(BASE / "static")), name="static")

    conn = connect(db_path)
    init_schema(conn)

    app.state.conn = conn
    app.state.config_path = Path(config_path)
    app.state.companies_path = Path(companies_path or Path(config_path).parent / "companies.toml")
    app.state.refreshing = False
    app.state.last_refresh: dict[str, object] | None = None
    app.state.catalog = load_catalog()
    app.state.catalog_models = {
        sid: models_for(sid) for sid in app.state.catalog
    }
    app.state.service_status: dict[str, dict[str, str]] = {}
    _app_state = app.state
    app.state.service_status = _status_for(config().active_services())

    def render(request: Request, template: str, status_code: int = 200, **ctx) -> HTMLResponse:
        profile = _load_profile(conn)
        base = {"request": request, "profile": profile, "degrees": DEGREES}
        base.update(ctx)
        return templates.TemplateResponse(request, template, base, status_code=status_code)

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request):
        profile = _load_profile(conn)
        if not profile.degree or not profile.graduation_year:
            return RedirectResponse("/profile", status_code=303)
        return render(
            request, "index.html", groups=_results(conn, profile), last=app.state.last_refresh
        )

    @app.get("/profile", response_class=HTMLResponse)
    def profile_page(request: Request, saved: int = 0, error: str = ""):
        return render(request, "profile.html", saved=saved, error=error)

    @app.post("/profile")
    async def profile_save(request: Request):
        form = await request.form()
        year = _int_or_none(form.get("graduation_year"))
        study = _int_or_none(form.get("year_of_study"))
        if year is None or not 2000 <= year <= 2100:
            return render(
                request, "profile.html", status_code=400,
                error="Graduation year must be a year like 2028", saved=0,
            )
        if study is None or not 1 <= study <= 5:
            return render(
                request, "profile.html", status_code=400,
                error="Year of study must be 1–5", saved=0,
            )

        cities = [normalize_city(c) for c in str(form.get("city", "")).split(",") if c.strip()]
        text = f"{form.get('specialisation', '')} {form.get('skills', '')}"
        _save_profile(
            conn,
            Profile(
                name=str(form.get("name", "")).strip(),
                degree=str(form.get("degree", "")),
                specialisation=str(form.get("specialisation", "")).strip(),
                year_of_study=study,
                graduation_year=year,
                cities=cities,
                remote_ok=form.get("remote_ok") is not None,
                skills=extract(text, {}, default_taxonomy()).skills,
            ),
        )
        return RedirectResponse("/profile?saved=1", status_code=303)

    @app.post("/profile/resume", response_class=HTMLResponse)
    async def profile_resume(request: Request):
        form = await request.form()
        upload = form.get("resume")
        if upload is None or not getattr(upload, "filename", ""):
            return render(request, "profile.html", error="Choose a PDF first", saved=0)
        try:
            text = pdf_text(await upload.read())
        except NoTextLayer as exc:
            return render(request, "profile.html", error=str(exc), saved=0)

        current = _load_profile(conn)
        llm = client()
        error = ""
        if llm.enabled:
            try:
                data = parse_resume(text, llm)
            except (FreeTokensExhausted, LLMError) as exc:
                error = str(exc)
            else:
                current.name = data.get("name") or current.name
                current.degree = data.get("degree") or current.degree
                current.specialisation = data.get("specialisation") or current.specialisation
                current.year_of_study = data.get("year_of_study") or current.year_of_study
                current.graduation_year = data.get("graduation_year") or current.graduation_year
                current.cities = [data["city"]] if data.get("city") else current.cities
        rules = extract(text, {}, default_taxonomy())
        if not current.degree and rules.degree_types:
            current.degree = sorted(rules.degree_types)[0]
        if not current.graduation_year and rules.grad_years:
            current.graduation_year = sorted(rules.grad_years)[0]
        current.skills = current.skills | rules.skills
        _save_profile(conn, current)
        return render(request, "profile.html", saved=0 if error else 1, error=error)

    @app.get("/job/{job_id}", response_class=HTMLResponse)
    def job_detail(request: Request, job_id: int):
        row = conn.execute("select * from jobs where id = ?", (job_id,)).fetchone()
        if row is None:
            return HTMLResponse("No such job", status_code=404)
        job = _job_from_row(row)
        verdict = evaluate(job, load_requirements(conn, job.id), _load_profile(conn))
        saved = conn.execute("select state from saved where job_id = ?", (job_id,)).fetchone()
        return render(
            request,
            "job.html",
            job=job,
            verdict=verdict,
            saved=saved["state"] if saved else "",
        )

    @app.post("/saved/{job_id}")
    async def saved_toggle(job_id: int, request: Request):
        form = await request.form()
        state = str(form.get("state", ""))
        if state not in {"saved", "applied", "dismissed"}:
            return HTMLResponse("Bad state", status_code=400)
        conn.execute(
            "insert into saved (job_id, state) values (?, ?)"
            " on conflict(job_id) do update set state = excluded.state",
            (job_id, state),
        )
        conn.commit()
        return RedirectResponse(request.headers.get("referer", f"/job/{job_id}"), status_code=303)

    @app.get("/paste", response_class=HTMLResponse)
    def paste_page(request: Request):
        return render(request, "paste.html", values={})

    @app.post("/paste")
    async def paste_submit(request: Request):
        form = await request.form()
        values = {
            name: str(form.get(name, ""))
            for name in ("company", "title", "city", "apply_url", "description")
        }
        city = values["city"].strip()
        try:
            job_id = insert_raw(
                conn,
                RawJob(
                    source="paste",
                    source_id=str(uuid.uuid4()),
                    company=values["company"].strip() or "Unknown",
                    title=values["title"].strip() or "Untitled",
                    locations=[city] if city else [],
                    description=values["description"],
                    apply_url=values["apply_url"].strip(),
                ),
                datetime.now(),
                client(),
            )
        except (FreeTokensExhausted, LLMError) as exc:
            return render(request, "paste.html", error=str(exc), values=values)
        return RedirectResponse(f"/job/{job_id}", status_code=303)

    @app.get("/demo", response_class=HTMLResponse)
    def demo(request: Request):
        profile = _load_profile(conn)
        if not profile.degree:
            profile = Profile(
                name="Demo student", degree="BVOC", specialisation="AIDS",
                year_of_study=2, graduation_year=2028, cities=["mumbai"], skills={"python", "sql"},
            )

        samples = [
            (
                Job(company="Sample Analytics", title="Data Science Intern", locations=["Mumbai"],
                    description="Python, SQL. 2028 batch. Stipend Rs. 20,000/month.",
                    apply_url="https://example.com/apply/1"),
                Requirements(degree_types={"ANY"}, grad_years={2028}, skills={"python", "sql"}),
            ),
            (
                Job(company="Sample Systems", title="Graduate Engineer Trainee", locations=["Pune"],
                    description="B.Tech only, 2027 batch.",
                    apply_url="https://example.com/apply/2"),
                Requirements(degree_types={"ENGINEERING_UG"}, grad_years={2027}, skills={"c"}),
            ),
            (
                Job(company="Sample Studio", title="Design Intern", locations=["Bengaluru"],
                    description="Portfolio required.",
                    apply_url="https://example.com/apply/3"),
                Requirements(),
            ),
        ]
        demo_jobs = [(job, evaluate(job, req, profile)) for job, req in samples]
        return render(request, "demo.html", demo_jobs=demo_jobs, demo_profile=profile)

    @app.get("/setup", response_class=HTMLResponse)
    def setup_page(request: Request, saved: int = 0, error: str = ""):
        cfg = config()
        services = cfg.active_services()
        stored = Config.load(app.state.config_path)
        hints = {}
        for service in services:
            env_key = os.environ.get(f"JFINDER_{service.id.upper().replace('-', '_')}_API_KEY")
            if not env_key and not stored.services and service.id == cfg.llm_provider:
                env_key = os.environ.get("JFINDER_LLM_API_KEY")
            if env_key:
                hints[service.id] = "set by environment"
            elif service.api_key:
                hints[service.id] = f"saved ····{service.api_key[-4:]}"
            else:
                hints[service.id] = "no key saved"
        if os.environ.get("JFINDER_ADZUNA_APP_KEY"):
            adzuna_key_hint = "set by environment"
        elif stored.adzuna_app_key:
            adzuna_key_hint = "saved"
        else:
            adzuna_key_hint = "no key saved"
        return render(
            request,
            "setup.html",
            config=cfg,
            services=services,
            hints=hints,
            adzuna_key_hint=adzuna_key_hint,
            catalog=app.state.catalog,
            catalog_models=app.state.catalog_models,
            status=app.state.service_status,
            saved=saved,
            error=error,
            companies=app.state.companies_path.exists(),
            last=app.state.last_refresh,
        )

    @app.post("/setup/llm", response_class=HTMLResponse)
    async def setup_llm(request: Request):
        form = await request.form()
        cfg = Config.load(app.state.config_path)
        if "default_city" in form:
            cfg.default_city = str(form.get("default_city", "")).strip()
        if "adzuna_app_id" in form and not os.environ.get("JFINDER_ADZUNA_APP_ID"):
            cfg.adzuna_app_id = str(form.get("adzuna_app_id", "")).strip()
        key = str(form.get("adzuna_app_key", "")).strip()
        if key and not os.environ.get("JFINDER_ADZUNA_APP_KEY"):
            cfg.adzuna_app_key = key
        requested = str(form.get("new_service", "")).strip()
        new_id = (
            str(form.get("custom_id", "")).strip() if requested == "custom" else requested
        )
        if new_id and all(s.id != new_id for s in cfg.services):
            cfg.services.append(
                Service(
                    id=new_id,
                    kind=str(form.get("custom_kind") or "openai"),
                    base_url=str(form.get("custom_base_url") or "").strip(),
                    selected_model=str(form.get("new_model", "")).strip(),
                )
            )
        for service in cfg.services:
            prefix = f"service_{service.id}"
            key = form.get(f"{prefix}_api_key")
            if key is not None and str(key).strip():
                service.api_key = str(key).strip()
            model = form.get(f"{prefix}_selected_model")
            if model is not None and str(model).strip():
                service.selected_model = str(model).strip()
        cfg.save(app.state.config_path)
        app.state.service_status = _status_for(cfg.active_services())
        return RedirectResponse("/setup?saved=1", status_code=303)

    def _service_for(sid: str) -> Service | None:
        entry = app.state.catalog.get(sid, {})
        service = next((s for s in config().active_services() if s.id == sid), None)
        if service is None:
            if not entry:
                return None
            return Service(
                id=sid, kind=entry.get("kind", "openai"), base_url=entry.get("base_url", "")
            )
        return replace(
            service,
            kind=service.kind or entry.get("kind", "openai"),
            base_url=service.base_url or entry.get("base_url", ""),
        )

    def _status_row(sid: str) -> dict[str, str]:
        return app.state.service_status.setdefault(
            sid, {"key": "not checked", "model": "available", "allowance": "tokens unknown"}
        )

    @app.post("/setup/service/check")
    async def service_check(request: Request):
        form = await request.form()
        sid = str(form.get("id", "")).strip()
        service = _service_for(sid)
        if service is not None:
            with httpx.Client(timeout=20) as http:
                key_state, allowance = adapter_for(service, http).check_key()
            _status_row(sid).update(
                {"key": key_state, "allowance": allowance or "tokens unknown"}
            )
        return RedirectResponse("/setup", status_code=303)

    @app.post("/setup/service/refresh")
    async def service_refresh(request: Request):
        form = await request.form()
        sid = str(form.get("id", "")).strip()
        service = _service_for(sid)
        if service is not None:
            with httpx.Client(timeout=20) as http:
                ids = adapter_for(service, http).list_models()
            app.state.catalog_models[sid] = models_for(sid, ids)
        return RedirectResponse("/setup", status_code=303)

    @app.post("/setup/service/remove")
    async def service_remove(request: Request):
        form = await request.form()
        sid = str(form.get("id", "")).strip()
        cfg = Config.load(app.state.config_path)
        cfg.services = [s for s in cfg.services if s.id != sid]
        if not cfg.services and cfg.llm_provider == sid:
            cfg.llm_provider = ""
            cfg.llm_api_key = ""
            cfg.llm_model = ""
        cfg.save(app.state.config_path)
        app.state.service_status.pop(sid, None)
        return RedirectResponse("/setup", status_code=303)

    @app.post("/refresh")
    def start_refresh():
        if app.state.refreshing:
            return Response("A refresh is already running", status_code=409)
        app.state.refreshing = True

        def run():
            try:
                with httpx.Client(timeout=20, follow_redirects=True) as http:
                    sources = build_sources(app.state.companies_path, config(), http)
                    llm = client()
                    app.state.last_refresh = refresh(conn, sources, datetime.now(), llm)
                    router = getattr(llm, "router", None)
                    if router is not None:
                        app.state.service_status = router.status()
            finally:
                app.state.refreshing = False

        threading.Thread(target=run, daemon=True).start()
        return Response("Refreshing", status_code=202)

    return app

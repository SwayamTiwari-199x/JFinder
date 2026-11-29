# REFERENCE.md — where to look things up

Lookup table for this repo. Facts only; nothing here is aspirational.
Rules live in `RULE.md`, current state in `KNOWLEDGE.md`.

---

## Repo and remote

| | |
|---|---|
| Repo | `github.com/SwayamTiwari-199x/JFinder` (personal account) |
| Remote | `git@github.com-personal:SwayamTiwari-199x/JFinder.git` |
| Branch | `main` |
| Interpreter | `.venv\Scripts\python.exe` (Python 3.11.9) |

`python` on PATH is a broken WindowsApps shim. Always call the venv path.
PowerShell reports `git push` as exit code 1 because git writes progress to
stderr — the push still succeeds.

## Commands

```powershell
.venv\Scripts\python.exe -m pytest -q                 # full suite, no network
.venv\Scripts\python.exe -m ruff check .               # lint gate
.venv\Scripts\python.exe -m pytest --cov=jfinder --cov-fail-under=85   # test gate
.venv\Scripts\python.exe -m jfinder                   # run from source
.venv\Scripts\python.exe -m PyInstaller --noconfirm jfinder.spec   # build EXE
.venv\Scripts\python.exe scripts\exe_smoke.py         # release gate (manual, network)
```

Install the gate tools with `uv pip install --python .venv\Scripts\python.exe -r
requirements-dev.txt`. CI installs the same file and runs the same commands.

Build output: `dist/JFinder/JFinder.exe` (onedir). Data files land in
`dist/JFinder/_internal/`, not beside the exe.

## CI

| Workflow | Trigger | Checks |
|---|---|---|
| `.github/workflows/ci.yml` | push / PR to `main` | `lint`, `test`, `build` (in that order) + artifact |
| `.github/workflows/release.yml` | tag `v*` | same gates, then publishes `JFinder-windows.zip` |

`.github/pull_request_template.md` asks for the stage, gate results and evidence.

## Configuration

`config.toml` beside the app (gitignored), or `JFINDER_*` environment variables.
Every field is optional.

| Key | Env override | Default | Notes |
|---|---|---|---|
| `llm_provider` | — | `groq` | `groq` or `gemini` |
| `llm_base_url` | — | `https://api.groq.com/openai/v1` | |
| `llm_model` | `JFINDER_LLM_MODEL` | `openai/gpt-oss-20b` | |
| `llm_api_key` | `JFINDER_LLM_API_KEY` | empty | empty = rules only |
| `default_city` | — | empty | saved but not yet used to prefill |
| `adzuna_app_id` | `JFINDER_ADZUNA_APP_ID` | empty | both required to enable Adzuna |
| `adzuna_app_key` | `JFINDER_ADZUNA_APP_KEY` | empty | |

## ATS endpoints used

Only these. Adding any other source must be reconciled with `RULE.md` §3.

| Source | Endpoint | Auth | Notes |
|---|---|---|---|
| Greenhouse | `https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true` | none | 404 = bad token |
| Lever | `https://api.lever.co/v0/postings/{company}?mode=json` | none | |
| Workday | `POST https://{tenant}.{wd}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs` | none | body: `{appliedFacets, limit, offset, searchText}` |
| Workday detail | `GET https://{tenant}.{wd}.myworkdayjobs.com/wday/cxs/{tenant}/{site}{externalPath}` | none | list carries no description |
| Adzuna | `https://api.adzuna.com/v1/api/jobs/in/search/{page}` | `app_id` + `app_key` | not a company board |

Workday measured facts (2026-11-28): `limit` above 20 is rejected with HTTP 400;
a page costs ~3.6 s; a large tenant reports up to 2,000 intern postings; bursts
produce HTTP 429. Hence `max_pages=10` in `fetch_workday`.

## Free keys

| Service | Where | Card needed |
|---|---|---|
| Groq | `console.groq.com` | no |
| Google Gemini | `aistudio.google.com` | no |
| Adzuna | `developer.adzuna.com` | no |

Google says Gemini's free tier uses submitted content to improve its products.
Groq is the default; Groq says inference inputs are not retained by default.

## Degree enum

`ENGINEERING_UG, BSC, BVOC, BCA, MCA, MTECH, MSC, ANY`

`B.Tech` / `BE` / `B.E.` → `ENGINEERING_UG`. `any graduate` / `any discipline` → `ANY`.

## Routes

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | matches (redirects to `/profile` until a profile exists) |
| GET/POST | `/profile` | profile form |
| POST | `/profile/resume` | PDF upload → profile prefill |
| GET | `/job/{job_id}` | one posting, full detail |
| POST | `/saved/{job_id}` | toggle saved |
| GET/POST | `/paste` | paste a posting to evaluate |
| GET | `/demo` | worked example, writes nothing |
| GET | `/setup` | settings |
| POST | `/setup/llm` | save settings |
| POST | `/refresh` | start a background refresh (202) |

## File map

| Path | Holds |
|---|---|
| `jfinder/app.py` | `create_app`, every route, `_build_adapters`, `_results`, `flag_text` |
| `jfinder/db.py` | schema DDL, `connect(check_same_thread=False, timeout=30)` |
| `jfinder/match.py` | `evaluate` → `Verdict` |
| `jfinder/ingest/` | `workday.py`, `greenhouse.py`, `lever.py`, `adzuna.py`, `runner.py`, `store.py`, `normalize.py` |
| `jfinder/extract/` | `rules.py` (default), `llm.py`, `skills.py`, `pdf.py` |
| `skills.toml` | skill taxonomy, ~200 entries |
| `companies.seed.toml` | 15 verified Greenhouse boards |
| `companies.seed.notes.md` | how the seed was built and what was excluded |
| `tests/` | 94 tests, fixtures in `conftest.py` |
| `jfinder.spec` | PyInstaller onedir build |
| `scripts/exe_smoke.py` | verifies the frozen build end to end |
| `pyproject.toml` | ruff, pytest and coverage settings |
| `requirements-dev.txt` | pinned lint/test/build tools |
| `.github/workflows/` | CI and release pipelines |

## Documents

| File | Answers |
|---|---|
| `README.md` | how to install and use it |
| `RULE.md` | what must never be broken |
| `PROTOCOL.md` | how each stage is reviewed, tested and gated |
| `KNOWLEDGE.md` | what is known, and what is still unknown |
| `ISSUES.md` | open defects and their status |
| `STAGES.md` | what is finished, what is next |
| `GLOSSARY.md` | — does not exist yet |
| `docs/superpowers/specs/2026-11-27-jfinder-design.md` | the design spec |
| `docs/superpowers/plans/2026-11-27-jfinder.md` | the 14-task plan and its deviations |
| `docs/superpowers/plans/2026-11-28-stage-gated-delivery.md` | this CI/protocol plan |
| `docs/research/free-stack-nov-2026.md` | free-tier research |
| `docs/agents/*.md` | agent workflow notes (partly stale) |

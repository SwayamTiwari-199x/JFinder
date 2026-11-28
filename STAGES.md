# STAGES.md — completion checklist

Where the project actually stands. A box is only ticked when there is evidence
named next to it. Unticked means not done, not "probably fine".

`PROTOCOL.md` defines how a stage is entered, reviewed, tested and gated. This
file records the result. Last updated: 2026-11-28.

---

## S0 · Foundation
- [x] Repo at `github.com/SwayamTiwari-199x/JFinder`, pushed over the personal alias
- [x] Python 3.11 venv, `requirements.txt` pinned
- [x] `config.toml` + `JFINDER_*` env overrides, both optional
- [x] `.env.example` and `config.example.toml` shipped; secrets gitignored
- [x] SQLite schema, idempotent creation, no ORM
- **Evidence:** `git log`, `tests/test_config.py`, `tests/test_db.py`

## S1 · Ingestion
- [x] Greenhouse adapter
- [x] Lever adapter
- [x] Workday adapter (list + detail, India + intern filter)
- [x] Adzuna adapter, registered only when both keys are set
- [x] Runner isolates a failing source and keeps going
- [x] Dedupe across sources, employer-direct URL preferred
- [x] Workday pagination capped (`max_pages=10`)
- **Evidence:** `tests/test_adapters.py`, `tests/test_runner.py`, `tests/test_adzuna.py`
- [ ] Adzuna verified against a real response — **J-001**
- [ ] Workday usable in practice — **J-005, J-006**

## S2 · Extraction
- [x] Rules-first extraction: degree, batch year, experience, remote, stipend
- [x] Skill taxonomy (~200 entries) in `skills.toml`
- [x] LLM fallback, gated on a key being present
- [x] PDF text layer → profile prefill, with a clear refusal for image-only PDFs
- [x] Parser proven not to raise on hostile text
- **Evidence:** `tests/test_rules.py`, `tests/test_skills.py`, `tests/test_pdf.py`, `tests/test_llm.py`
- [ ] LLM verified against a live provider — **J-012**
- [ ] Real resumes parsed — **J-016**

## S3 · Matching
- [x] `evaluate` returns `location_status` + `eligibility` + retained `flags`
- [x] `unclear` is never `eligible`
- [x] Degree and batch mismatches always flagged, never hidden
- [x] Jaccard skill score for ordering only
- **Evidence:** `tests/test_match.py`

## S4 · UI
- [x] Setup, profile, resume upload, results, job detail, paste, demo, saved
- [x] One `_card.html` shared by results and demo
- [x] Refresh runs in the background and reports what it did
- [x] No dark mode, no charts, no dashboard (deliberate)
- **Evidence:** `tests/test_web.py`, manual run
- [ ] Owner is happy with it — **J-014**, deferred by request

## S5 · Packaging
- [x] PyInstaller onedir build → `dist/JFinder/JFinder.exe`
- [x] Bundled seed file is found inside `_internal/`
- [x] Frozen smoke test: fresh copy → seeds 15 boards → profile → 32 postings, 0 failures
- [x] `python -m jfinder` path still works
- **Evidence:** `scripts/exe_smoke.py`, run 2026-11-28 (SMOKE: PASS)
- [ ] Signed binary — **accepted**, needs a paid certificate, conflicts with ₹0
- [ ] macOS / Linux — **out of scope for v1**

## S6 · Coverage
- [x] 1,777 real Greenhouse tokens enumerated from Common Crawl
- [x] 1,362 valid boards confirmed live
- [x] 15 boards with India internships shipped as the seed
- [x] Seed method and exclusions documented
- **Evidence:** `companies.seed.notes.md`, `tests/test_seed.py`
- [ ] More than 15 boards — **J-008**
- [ ] Any Workday board — **J-005, J-006**
- [ ] Any Lever board — nothing verifiable was found

## S7 · Documentation and governance
- [x] `README.md` — install, free keys, adding companies, known limits
- [x] `RULE.md` — the twelve non-negotiables
- [x] `REFERENCE.md` — endpoints, commands, config, file map
- [x] `KNOWLEDGE.md` — known and unknown, in two lists
- [x] `ISSUES.md` — tracker of record
- [x] `STAGES.md` — this file
- [x] `PROTOCOL.md` — stage gates, review checklist, rollback
- [x] Design spec and 14-task plan in `docs/superpowers/`
- [ ] `GLOSSARY.md` — **J-013**
- [x] `docs/agents/issue-tracker.md` corrected — J-017

## S8 · Release
- [x] Pushed to `main`, working tree clean
- [ ] A student other than the author has installed and used it — **not attempted**

## S9 · Process and CI
- [x] `PROTOCOL.md` — per-stage review → test → gate → record loop
- [x] `pyproject.toml` — one config for lint, tests and coverage
- [x] `requirements-dev.txt` — pinned gate tools
- [x] `ruff check .` green at line-length 100
- [x] Coverage gate set at 85%; measured 92% before the gate was added
- [x] CI workflow: lint → test → build → artifact
- [x] Tag-triggered release workflow
- [x] PR template with the stage gate checklist
- [ ] First CI run observed on GitHub after push — **cannot be verified locally**
- [ ] Branch protection enabled on `main` — **blocked**, `gh` is the work account

---

## Next, in order

1. **S9 gate** — watch the first Actions run; if red, fix before any other work.
2. **J-013** — `GLOSSARY.md` so the agent docs stop pointing at a missing file.
3. **J-007** — prefill the city; small and visible.
4. **J-015** — show why a source failed; the logging already exists.
5. **J-001** — a free Adzuna key widens coverage more than anything else.
6. **J-006** — Workday only becomes worth it with server-side location filtering.
7. **S8** — get one real student to run it. Everything above is theory until then.

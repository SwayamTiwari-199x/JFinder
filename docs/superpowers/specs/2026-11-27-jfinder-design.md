# JFinder — Design

Date: 2026-11-27 (rev. 2, after builder review)
Status: approved for planning
Not committed: this directory is not a git repository yet (see `AGENTS.md`).

## 1. Intent

A free, local-first internship finder for students in India. The user uploads a resume,
confirms a short profile, and gets a short list of internships they are **actually eligible
for** — each with the reason it matches, and a link straight to the employer's application
page.

It runs on the user's own machine. There is no account and no server of ours. Nothing is sent
anywhere unless the user adds an LLM key, in which case the resume text they upload goes to
that provider and nowhere else. Anything that needs a paid service is bring-your-own-key (BYOK).

## 2. Why this exists

Students with no experience do not have a "finding jobs" problem. They have an **eligibility**
problem: they spend weeks applying to postings that were never open to them — wrong graduation
year, wrong degree, wrong city — and never learn which filter rejected them.

This is sharpest for BVoc students. A large share of Indian postings say "B.E./B.Tech only" or
"pursuing engineering". A BVoc AIDS student is filtered out by the ATS before a human reads the
resume, and nothing tells them so.

The product's core value is therefore **the eligibility gate and its explanation**, not the
matching. "AI matches your resume to jobs" is a solved, commoditised feature. "This posting
wants a B.Tech; you are BVoc; apply anyway, here is why" is not.

Secondary value: a legally sourced corpus of India internship postings, refreshed on demand,
which is useful on its own as a dataset.

## 3. Goals

- Works with **zero configuration and zero API keys**: ATS feeds require no authentication.
- One LLM key upgrades resume parsing from "fill the form yourself" to "pre-filled, then confirm".
- Every result carries a visible reason, including degree and graduation-year mismatches.
- Runs on Windows as a double-click EXE, and anywhere as `python -m jfinder`.
- Costs ₹0 to build, ship and run.
- Sources are legal: public ATS APIs only. No scraping.

## 4. Non-goals (v1)

- Auto-apply, cover letters, resume rewriting, interview prep.
- Email alerts, notifications, background scheduling.
- Accounts, login, hosting, multi-user, any server-side storage.
- macOS build (one GitHub Actions workflow later; the code is identical).
- Scraping LinkedIn, Indeed, Internshala, Naukri or Cutshort.

## 5. Anti-goals

These would make the project a failure even if it technically runs:

- Scraping a site that forbids it, and putting the author at legal risk.
- Collecting other people's resumes on infrastructure the author controls.
- A list of 5,000 jobs with no eligibility signal — volume instead of judgement.
- Any recurring bill.
- A demo that requires the visitor to configure three things before seeing anything.

## 6. Constraints

- **Geography:** India + remote only. Every user is assumed to be an Indian resident; no visa
  or work-authorisation logic.
- **Audience:** any student in India. BVoc AIDS is the starting cohort, not a constraint: the
  skill taxonomy, the degree enum and the company list are deliberately broad, because a
  commerce, design or mechanical student needs the same verdict.
- **Time:** ~11 working days (two milestones plus packaging).
- **Money:** zero. Free tiers only. No payment card.
- **No scraping.** ATS public feeds and licensed APIs only.

## 7. Decisions already made

| Decision | Choice |
|---|---|
| Distribution | Local web app, run from repo **and** packaged as a Windows EXE |
| Language / framework | Python, FastAPI, Jinja2 templates, server-rendered HTML |
| Database | SQLite (single file next to the app) |
| Accounts | None. One local profile |
| Keys | BYOK. Plaintext `config.toml` next to the app, same model as `aws configure` |
| Default LLM | Groq `openai/gpt-oss-20b`; Gemini selectable (its free tier trains on input, so it is labelled, not defaulted) |
| Resume parsing | LLM pre-fills the profile form; **the form is the source of truth** |
| Requirement extraction | Rules/regex first, LLM only for the ambiguous remainder |
| Result presentation | Eligible first; borderline and flagged visible and explained; never silently hidden |
| Degree mismatch | Always flagged, never hidden, never silently eligible |
| Demo | Synthetic data, rendered in memory, no key and no DB writes |

## 8. Architecture

### 8.1 Runtime shape

Single process. `python -m jfinder` starts uvicorn on a free port and opens the default
browser. All state lives in `jfinder.db` beside the executable. Refresh runs on demand, on
startup, and in a background thread so the UI stays responsive; there is no scheduler.

```
jfinder/
  __main__.py        # entrypoint: start uvicorn, open browser
  app.py             # FastAPI app, routes
  db.py              # SQLite connection, schema, migrations
  models.py          # dataclasses / pydantic models
  ingest/
    base.py          # Adapter protocol -> list[RawJob]
    workday.py
    greenhouse.py
    lever.py
    adzuna.py        # optional, keyed
    normalize.py     # dedupe key, city normalisation, India filter, title cleanup
  extract/
    rules.py         # regex + ATS metadata -> Requirements
    llm.py           # fallback extraction, strict JSON
    skills.py        # taxonomy matching
  match.py           # eligibility verdict + score + reasons
  templates/
  static/
  config.py          # config.toml load/save, env overrides
companies.toml       # seed list, user-editable
skills.toml          # canonical skill taxonomy + aliases
```

### 8.2 Data model

```sql
jobs(id, company, title, locations_json, remote, description,
     stipend_min, stipend_max, stipend_period,
     apply_url, posted_at, first_seen, last_seen, active)

job_sources(job_id, source, source_id, apply_url, last_seen,
            PRIMARY KEY (source, source_id))

requirements(job_id PK/FK, degree_types_json, min_year, max_year,
             grad_years_json, exp_years, skills_json, extracted_by)

profile(id=1, name, degree, specialisation, year_of_study, graduation_year,
        cities_json, remote_ok, skills_json, resume_hash)

saved(job_id PK, state)          -- saved | applied | dismissed

runs(id, started_at, finished_at, source, fetched, inserted, updated, errors)
```

- **Dedupe** is cross-source: key `sha1(company | normalised_title | primary_city)`. One `jobs`
  row may have many `job_sources` rows. `jobs.apply_url` is copied from the preferred source:
  employer-direct (Workday/Greenhouse/Lever) beats aggregator (Adzuna).
- **Locations are a list.** Workday and Lever routinely return multi-location postings, so
  `locations_json` is an array of normalised city strings; `remote` is a separate boolean.
- A job unseen for 14 days is set `active = false`; stale jobs are never shown.
- `stipend_*` are nullable and only populated when a regex finds a figure. They are a sort key
  only when present.

### 8.3 Ingestion

Adapters implement `fetch() -> list[RawJob]`. Endpoints:

- **Workday** — `POST https://{tenant}.wd{n}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs`
  with `{"appliedFacets":{},"limit":20,"offset":0,"searchText":"intern"}`; paginate by `offset`.
  Highest-value source for India: large GCCs and IT services run Workday.
- **Greenhouse** — `GET https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true`
- **Lever** — `GET https://api.lever.co/v0/postings/{company}?mode=json`
- **Adzuna** (optional, keyed) — `country=in`, `what=intern`, `results_per_page=50`

Company tokens live in `companies.toml`, grouped by adapter. Ships with a seed list; the user
edits it to add employers they care about. A failed adapter logs to `runs.errors` and does not
abort the run.

**India filter (applies to every source).** These endpoints return worldwide postings. A job is
kept only if a location string matches the India vocabulary (major cities, states, `India`,
`IN`, `Remote (India)`) or the adapter reports country `IN`. Everything else is dropped and
counted in `runs.errors`. Without this the corpus is mostly non-India noise.

**Title filter** (load-bearing, because the free pool is small): match
`intern | trainee | apprentice | graduate | GET | fresher | associate engineer` case-insensitively.

### 8.4 Extraction

Order matters; the LLM is a fallback, not the default.

1. **ATS metadata** — location, department, employment type, posted date.
2. **Regex** over title + description:
   - graduation years: `20\d\d` near `batch|graduat|passout|passing`
   - degree: `B\.?Tech|B\.?E\.?|BVoc|B\.?Voc|MCA|M\.?Tech|BSc|B\.?Sc|BCA|any graduate`
   - experience: `(\d+)\s*[-–]\s*(\d+)\s*year`, `fresher`, `no experience`
   - study year: `pre-final|final year|3rd year|third year`
   - remote: `remote|work from home|wfh`
   - stipend: `(?:₹|Rs\.?|INR)\s*([\d,]+)`
3. **Skills** — matched against `skills.toml`, a curated taxonomy of ~200 skills with aliases,
   covering engineering, data, design, marketing, finance, HR, sales, content and core
   mechanical/electrical/civil engineering. Whole-word match on title + description. No LLM
   here: it would run across the whole corpus for no accuracy gain.
4. **LLM fallback** only when degree or graduation year is still unknown and the description is
   non-empty. Strict JSON schema, temperature 0, one retry.

There is **no coverage target**. If a requirement remains unknown after all four steps, that is
recorded as unknown and handled by the verdict rules — not guessed at.

Budget: a refresh is ~100–200 new postings. Rules resolve the majority; the LLM handles the
residue, keeping daily token use inside a free tier's limit.

### 8.5 Eligibility

The verdict is **two orthogonal facts**, not one label — this fixes the earlier contradiction
where a wrong-city job hid its degree flag:

```python
location_status: "in_scope" | "far"
eligibility:     "eligible" | "borderline" | "unclear"
flags: list[Flag(field, posting_value, profile_value, kind)]
```

Rules, all evaluated; every flag is retained even when the location is `far`:

| Condition | Effect |
|---|---|
| No location matches profile cities and not remote | `location_status = far` |
| Remote posting and profile `remote_ok` is false | `location_status = far` |
| Graduation year outside the posting's batch | `eligibility = borderline`, flag |
| Degree family mismatch | `eligibility = borderline`, flag |
| Experience required exceeds profile | `eligibility = borderline`, flag |
| Degree or graduation year unknown after extraction | `eligibility = unclear`, flag `requirements unclear` |
| No condition fires | `eligibility = eligible` |

**Degree taxonomy.** A canonical enum: `ENGINEERING_UG, BSC, BVOC, BCA, MCA, MTECH, MSC, ANY`.
Extraction normalises every match into it. `B.Tech` / `BE` / `B.E.` all become
`ENGINEERING_UG`; `any graduate` / `any discipline` becomes `ANY`. Compatibility: `ANY` is
compatible with everything; otherwise the family must match exactly, and anything else is a
flag. Conservative on purpose — a false "eligible" is worse than a flag.

**Unknown is never `eligible` and never hidden.** It renders as "worth a shot — we couldn't read
the requirements", which is honest and still actionable.

Within `in_scope` + `eligible`, sort by skill overlap (Jaccard on canonical skill ids), then
recency, then whether a stipend is stated. Nothing is ever deleted from the result set.

### 8.6 UI

Five screens, server-rendered:

- `/setup` — first run: city, degree, year, graduation year, optional LLM key, "Test key".
- `/profile` — the form, plus resume upload (PDF → text → pre-fill → user confirms). The upload
  screen states plainly: *"Your resume text is sent to the LLM provider you configured, and
  nowhere else. Skip the key to keep it on your machine."*
- `/` — results: **Eligible** (default), **Worth a shot** (borderline and unclear, each with its
  flag), **Out of reach** (collapsed, flags still shown when expanded). Each card: company,
  title, locations, posted age, top matching skills, the why-line, and an **Apply** link that
  opens the employer page in a new tab.
- `/job/{id}` — full why-card, all reasons, link out.
- `/paste` — paste a posting (title, company, city, description) for anything the feeds miss.
  Persists with `source='paste'`, goes through the same extraction and dedupe. This is M1's
  only data source and the permanent escape hatch.

Plus a saved/applied toggle on each card (one table, two states).

No dark mode, no charts, no dashboard.

### 8.7 Demo

`/demo` renders a **synthetic** sample: one invented company, one invented posting, one invented
profile. It is constructed in memory, writes nothing to the database, and is labelled "sample
data". No real ATS text is committed to the repo — that would be republishing third-party
content and would trip the 14-day staleness rule.

First run goes to `/setup`, with "see a sample result" as the secondary button.

### 8.8 Configuration and BYOK

`config.toml` beside the app:

```toml
[llm]
provider = "groq"            # groq | gemini | openai-compatible
base_url = "https://api.groq.com/openai/v1"
model    = "openai/gpt-oss-20b"
api_key  = ""

[profile_defaults]
city = "Mumbai"

[jobs.adzuna]
app_id  = ""
app_key = ""
```

All three providers are reached through one OpenAI-compatible client, so "configurable" means
three fields. Environment variables override the file. The setup screen writes the file; users
can also edit it by hand. A "Test key" button makes one cheap call and reports the error verbatim.

No key → manual profile entry, no parsing, nothing leaves the machine. Job listings still work.

### 8.9 Packaging and distribution

- **Repo:** `pip install -r requirements.txt`, then `python -m jfinder`.
- **Windows EXE:** PyInstaller `--onedir` (not `--onefile`: fewer antivirus false positives),
  templates and static bundled with `--add-data`, `.spec` committed. ~50–80 MB.
- **macOS:** later, built on a free GitHub Actions `macos-latest` runner; unsigned, so
  right-click → Open on first launch.

## 9. Milestones

**M1 — the core, no network (days 1–3).** Skeleton, schema, profile form, `/paste`, extraction
rules, skills taxonomy, eligibility engine, results UI with the why-card, `/demo`. End-to-end
usable with pasted and synthetic data — the interesting half proven before any network code.

**M2 — real data (days 4–8).** Workday, Greenhouse and Lever adapters; India filter; normalise
and cross-source dedupe; refresh in a background thread; rules extraction over the corpus; LLM
resume parse and LLM fallback; saved/applied toggle.

**M3 — ship (days 9–11).** Setup screen, EXE build, README with screenshots and a demo GIF,
`companies.toml` seed list, optional Adzuna.

## 10. Risks

| Risk | Mitigation |
|---|---|
| The free India internship pool is small (~a few hundred) | Broad title filter; user-editable company list; `/paste` as the escape hatch |
| Workday endpoint shape varies per tenant | Start with 3 known tenants; fail per-adapter without aborting |
| PyInstaller fights FastAPI | Repo path ships regardless; EXE is additive |
| Free LLM rate limits | Rules-first extraction; LLM only for residue; provider is config, not code |
| BVoc gets filtered at the ATS regardless of skill | Say so explicitly — this is the product, not a bug |
| Degree taxonomy produces false mismatches | Conservative map; unknown is `unclear`, never a silent mismatch |

## 11. Left to the builder

- The seed company list (`companies.toml`): pick India-based Workday tenants plus employers
  across fields; the author does not have a list.
- Visual design of the five screens.
- Exact scoring weights within `eligible` (settled: Jaccard over canonical skill ids).
- The initial `skills.toml` contents and the full regex set, expanded from real postings in M2
  (settled: ~200 skills across fields, aliases included).

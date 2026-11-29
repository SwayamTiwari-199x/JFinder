# KNOWLEDGE.md — what is known, and what is not

Two lists. The first is verified and safe to rely on. The second is genuinely
unknown, and pretending otherwise is how this project breaks.

Last updated: 2026-11-30.

---

# Known

## Product

- JFinder is a **local** internship finder for students in India. It runs on the
  student's machine, not ours.
- It is **BYOK** and works with **zero keys**: ATS boards need no auth, and
  requirement extraction falls back to rules.
- The value proposition is the *reason*, not the listing: every job carries the
  requirements that were read and the flags where the student does not match.
- v1 deliberately excludes: auto-apply, cover letters, alerts, resume rewriting,
  accounts, hosting, a macOS build.
- Model calls are free-only in v1: Groq is the default service, Gemini is
  selectable, and Google's free tier says submitted content is used to improve its
  products. Paid models are disabled in Settings and never called. Zero keys still
  work through rules-based extraction.
- The UI is accepted but not liked by its owner; a redesign is planned.

## Architecture

- Python 3.11+, FastAPI, Jinja2, SQLite, `tomllib`, `httpx`, `pypdf`, PyInstaller.
- One SQLite file (`jfinder.db`), no ORM, no migrations. Single profile,
  `profile.id = 1`.
- Pipeline: adapter → `RawJob` → `insert_raw` → `extract_requirements` →
  `evaluate` → grouped results.
- `insert_raw` writes requirements in the same call, so no job can exist without
  a requirements row.
- Verdict = `location_status` (`in_scope` / `far`) + `eligibility`
  (`eligible` / `borderline` / `unclear`) + retained `flags`.
- Scoring is Jaccard over canonical skill ids.
- Adzuna is registered only when both `adzuna_app_id` and `adzuna_app_key` are
  set, because it is a search API rather than a company board.
- A `Source` pairs an explicit name with a fetch function. `failure_reason` turns
  an exception into a fixed label; neither raw error text nor a request URL is
  stored, logged or rendered, because Adzuna puts keys in its request URL.
- `runs.reason` holds the safe label for a failed source. Existing databases get
  the column on startup through a guarded `ALTER TABLE`.
- `config.toml` holds a service registry: each service has its own key and selected
  model. Paid options are disabled in v1; `JFINDER_*` values are merged for use only
  and are never written back; Settings labels them `set by environment`.
- `model_catalog.toml` bundles free model ids and metadata paths. Settings groups
  models by service and marks each free or paid; refreshed ids are merged into
  the picker and the router's candidate set.
- The router calls free models only. A `busy (429)` model cools down for 60
  seconds; exhaustion is reported with the fixed sentence, never a paid fallback.
  All status text comes from a fixed label set.
- `sha256(title + "\n" + description)` lets one LLM extraction be reused by every
  posting with the same title and description, keeping `extracted_by`.

## Verification status

- **139 tests pass, no live provider calls.** Adapters use fixtures and
  `httpx.MockTransport`; key checks, model refresh and allowance headers are
  mocked too.
- Coverage is **89.21%** with an enforced floor of 85% (`--cov-fail-under=85`).
- `ruff check .` is clean at line-length 100 with rules E, F, W and I.
- Two `CI` runs were green on GitHub on 2026-11-28 (`0027bb0`, `bea0a1f`), so the
  `lint`, `test` and `build` check names exist in the repository. (J-018)
- The PyInstaller build gate was green locally on 2026-11-30 after the
  multi-service change; `dist/JFinder/JFinder.exe` and
  `_internal/jfinder/model_catalog.toml` are present. The release gate
  (`exe_smoke.py`) has not been re-run for this build.
- The frozen EXE was verified end to end on 2026-11-28: a fresh copy seeds
  `companies.toml`, accepts a profile, and refreshes **32 postings from 15 boards
  with 0 failed sources**.
- A real profile (B.Voc AIDS, 2028, Mumbai, python+sql) against real postings
  produced 0 eligible, 6 borderline, 26 far — with honest "we couldn't read the
  requirements" flags rather than false positives.

## The company list

- 1,777 real Greenhouse tokens were enumerated from the **Common Crawl** index
  (`CC-MAIN-2026-47`); 1,362 were valid boards; **15 had India internships** and
  are shipped as `companies.seed.toml`.
- Token guessing does not work: 84 of 85 hand-guessed tokens returned 404.
- Board tokens are stable, so the seed keeps working; the *postings* on them are
  not stable.
- Workday measured behaviour: `limit` > 20 → HTTP 400; ~3.6 s per page; large
  tenants report up to 2,000 intern postings; bursts → HTTP 429.

## Failure modes actually seen

- A money regex matched `rs,` inside "others," and crashed extraction, rolling
  back whole boards (fixed, J-002).
- The frozen build looked for the seed beside the exe instead of in `_internal/`,
  so a fresh install had no boards at all (fixed, J-003).
- Workday 429s are **burst-triggered and per-IP**, not a permanent block; they
  clear after a pause (J-005).

---

# Unknown

Each of these is a real gap. None should be described as working.

## Never exercised

- **Adzuna has never returned a real response.** The adapter is written to the
  documented contract; no key has ever been used. Treat its field mapping as a
  guess. (J-001)
- **LLM extraction has never run against a live provider.** No key was ever
  supplied; every test uses a mock. Model quality, JSON conformance and failure
  behaviour are unmeasured. (J-012)
- **Key checks, model refresh and allowance headers have never hit a real
  provider.** The fixed labels are proven by mocks only; real header names and
  free-tier limits for a user's key are unmeasured.
- **The frozen smoke test has not been re-run for the multi-service build.** The
  2026-11-28 smoke passed for the earlier single-provider UI only.
- **No real resume PDF has been parsed.** Tests use a synthetic PDF built with
  `pypdf`. Real resumes — two-column, scanned, image-only, heavy fonts — are
  untested. (J-016)
- **The release workflow has never published an artefact.** The `v*` tag path and
  its zip step are untested end to end. (J-019)

## Accuracy, unmeasured

- **Is the eligibility verdict right?** There is no labelled ground truth. Nobody
  has checked a batch of verdicts against the actual postings by hand.
- **Is stipend parsing accurate?** It is a regex. It reads formats it was written
  for and flags the rest; its error rate on real postings is unknown.
- **Is the skill taxonomy the right ~200 skills?** Chosen by hand. No measurement
  of coverage or of how often a real posting names a skill that is missing.

## Coverage

- **15 boards is not a job market.** Coverage of Indian employers is thin and
  biased toward companies that happen to use Greenhouse.
- **Workday contributes nothing yet.** Eight tenants are known and reachable, but
  the India-filtered yield inside the page cap was 0 at check time, and some
  tenants 429 on contact. (J-006)
- **Lever contributes nothing.** The Common Crawl index held one Lever URL, so no
  tokens could be verified.
- **How many internships actually exist in India at any moment** — unknown. No
  baseline was measured, so "did it find everything?" cannot be answered.

## Environment

- **Windows only.** macOS and Linux were never built or run.
- **The EXE is unsigned.** SmartScreen warns once on first run. Signing needs a
  paid certificate and conflicts with the ₹0 rule, so this is accepted, not fixed.
- **Behaviour on a machine without the MSVC runtime / a fresh Windows install**
  is untested; PyInstaller bundles most of it but this was not proven.
- **Whether Windows Firewall prompts** for the unsigned exe's outbound requests
  is unconfirmed.
- **Branch protection on `main` is not fully verified.** A rule exists and
  applies to `main`, but the three required checkboxes have not been read back.
  (J-020)
- **`gh` here is still the work account.** The multi-service branch is local
  only; personal auth or a personal `GH_TOKEN` is needed before any `gh` issue,
  PR or remote command in this repo.

## Design tension, unresolved

- **Rules-only extraction says "unclear" a lot.** With no key, many postings
  return "we couldn't read the requirements". That is honest, but it is also a
  weaker product, and how much it helps in practice is unmeasured. (J-011)
- **`default_city` is stored but never used** to prefill anything. (J-007)
- **`updated` is a count difference, and rollback cannot undo committed jobs.**
  A failed source may leave rows written earlier in that same source. (J-021)
- **Failure reasons are fixed labels, not diagnostics.** They are safe to show,
  but cannot tell you which URL or payload failed; full logs are deliberately
  kept out of the UI and database.
- **Page-capping Workday trades completeness for not being rate-limited.** The
  right number is unknown; 10 was chosen to keep a refresh under a minute.

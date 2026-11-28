# ISSUES.md — open defects and their status

Local tracker. `gh` is authenticated as the work account and must not be used
here (`RULE.md` §12), so this file is the tracker of record until that changes.

Format: ID, status, one-line symptom, then what would close it.
Status is one of `OPEN`, `FIXED`, `ACCEPTED` (deliberate, with a reason), `BLOCKED`.

---

## Open

### J-001 — Adzuna has never returned a real response
`BLOCKED` on having no API key.

The adapter is written to Adzuna's documented contract and its field mapping has
never been seen working. It is off by default, so no user is currently harmed.

**Closes when:** a real key produces a response that `fetch_adzuna` parses into
`RawJob`s, and a test fixture is captured from that response.

### J-005 — Workday returns HTTP 429 for most tenants
`OPEN`

Eight tenants are known and reachable, but on 2026-11-28 only Accenture and Intel
answered; BrowserStack, Citi, Mastercard, Micron, Target and Workday all returned
429, even sequentially with 6-second gaps. The 429s are per-IP and burst-triggered
— Accenture answered fine minutes after failing.

**Closes when:** a refresh over all eight tenants completes with no 429. Likely
needs slower pacing and backoff rather than a code change.

### J-006 — Workday yields no India internships inside the page cap
`OPEN`

Accenture reports up to 2,000 "intern" postings and accepts at most 20 per page
at ~3.6 s each, so full pagination would take ~6 minutes and trip 429. With
`max_pages=10` (200 postings), both Accenture and Intel returned **0** India
internships. The cap protects the app but samples too little to be useful.

**Closes when:** location is filtered server-side. Workday's `appliedFacets`
takes a country facet, but the facet id is per-tenant and Accenture does not
expose a location facet at all. Needs investigation per tenant.

### J-007 — `default_city` is saved and never used
`OPEN`

The setting round-trips through `config.toml` and prefills nothing.

**Closes when:** the profile form uses it as the initial city.

### J-008 — Company coverage is thin
`OPEN`

15 Greenhouse boards. Lever contributed nothing (one URL in the crawl index).
Workday contributed nothing (J-005, J-006).

**Closes when:** more boards are verified, or an Adzuna key adds broad search.

### J-011 — Rules-only extraction reports "unclear" often
`OPEN` — partly by design.

Without an LLM key, many postings cannot be read and are honestly flagged
"we couldn't read the requirements". Correct, but a weaker product. Whether it
helps in practice is unmeasured.

**Closes when:** either the rules cover more posting shapes, or the UI makes the
next step obvious (e.g. "open the posting and paste the key lines").

### J-012 — LLM extraction never ran against a live provider
`BLOCKED` on having no key.

Every LLM test uses a mock. Real model output — JSON conformance, rate limits,
bad-key handling — is unmeasured.

**Closes when:** one real Groq call parses a real posting, and the result is
recorded.

### J-013 — `GLOSSARY.md` does not exist
`OPEN`

`AGENTS.md` and `docs/agents/domain.md` both point at it.

**Closes when:** the domain terms actually in use (verdict, flag, requirement,
in_scope, borderline, unclear) are defined in one place.

### J-015 — A failed source's reason is not visible in the UI
`OPEN`

`refresh()` now logs the exception, but the results page only shows
`N sources failed`. A student cannot tell a dead board from a network blip.

**Closes when:** the `runs` row carries a short reason and the page shows it.

### J-016 — No real resume PDF has been parsed
`OPEN`

`tests/test_pdf.py` builds a synthetic text-layer PDF. Two-column, scanned and
image-only resumes are untested; image-only is detected and refused, which is
correct but unproven on real files.

**Closes when:** a handful of real resumes are run through `/profile/resume`.

### J-018 — CI has never run on GitHub
`OPEN`

`.github/workflows/ci.yml` parses and its three commands are green locally, but
no Actions run has been observed. Until it runs, the pipeline is written code,
not evidence.

**Closes when:** a pushed commit shows `lint`, `test` and `build` all green in
Actions, with the build artifact present.

### J-019 — The release workflow has never published an artefact
`OPEN`

`.github/workflows/release.yml` runs the same gates on a `v*` tag, then zips and
publishes the onedir build. The tag path, zip step and release upload are
untested.

**Closes when:** one tagged release has been published and the downloaded zip
passes `scripts/exe_smoke.py` on a fresh copy.

### J-020 — Branch protection is not enabled on `main`
`OPEN`

The gate cannot be enforced by GitHub until protection is set in the repo's
settings. It cannot be set from this directory because `gh` is authenticated as
the work account (`TZM-Swayam`), so commands here would target the wrong repo.

**Closes when:** `main` requires the `lint`, `test` and `build` checks before a
pull request can merge. Needs an admin in a browser or a personal `gh` login.

### J-014 — UI is accepted but disliked
`ACCEPTED` for now, at the owner's request.

Templates and the single CSS file are independent of all logic, so a redesign
touches nothing else.

---

## Fixed

### J-002 — Money regex killed whole boards — `FIXED` 2026-11-28
`_MONEY` matched the `rs,` inside ordinary words ("others,", "hours,") and then
raised `ValueError: invalid literal for int()`. The exception rolled back every
job on that board and was counted as a failed source: 14 of 15 boards returned
nothing while the UI said only "14 sources failed".

Fixed at the regex — a currency word needs a word boundary, and an amount must
start with a digit. `test_extract_never_raises_on_hostile_text` now runs the
parser over 22 hostile strings.

### J-003 — Frozen build never found the seed file — `FIXED` 2026-11-28
PyInstaller onedir puts data files in `_internal/`, but `app_dir()` returns the
exe's folder, so `companies.seed.toml` was never copied and a fresh install had
no `companies.toml` at all — `/refresh` did nothing.

Fixed by falling back to `_MEIPASS`, the pattern `skills.py` already used.
Verified: a fresh copy seeds 15 boards and refreshes 32 postings.

### J-004 — Workday pagination was unbounded — `FIXED` 2026-11-28
The adapter paged until `total`, so a tenant reporting 2,000 postings meant 100
sequential requests at ~3.6 s — six minutes and a guaranteed 429.

Fixed with `max_pages=10`, covered by `test_workday_stops_at_max_pages`.

### J-017 — Issue tracker agent docs were stale — `FIXED` 2026-11-28
`docs/agents/issue-tracker.md` claimed the directory was not yet a git repository
and told the reader to run `git init`. It is a repo on `main` with the remote
configured. Corrected, and it now points at this file while `gh` stays on the
work account.

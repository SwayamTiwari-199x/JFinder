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

### J-016 — No real resume PDF has been parsed
`OPEN`

`tests/test_pdf.py` builds a synthetic text-layer PDF. Two-column, scanned and
image-only resumes are untested; image-only is detected and refused, which is
correct but unproven on real files.

**Closes when:** a handful of real resumes are run through `/profile/resume`.

### J-019 — The release workflow has never published an artefact
`OPEN`

`.github/workflows/release.yml` runs the same gates on a `v*` tag, then zips and
publishes the onedir build. The tag path, zip step and release upload are
untested.

**Closes when:** one tagged release has been published and the downloaded zip
passes `scripts/exe_smoke.py` on a fresh copy.

### J-020 — Branch protection on `main` is not fully verified
`OPEN` — rule created on 2026-11-30, checkboxes not yet confirmed

The Branches tab shows a classic rule for `main` applying to 1 branch. What is
still unconfirmed is that *Require a pull request before merging*, *Require
status checks to pass before merging* (`lint`, `test`, `build`) and *Do not allow
bypassing the above settings* are all ticked.

**Closes when:** those three settings are read back from the rule's Edit page.
Needs an admin in a browser; `gh` here is still the work account.

### J-021 — `updated` is guessed and rollback cannot undo committed jobs
`OPEN` — deferred to candidate 5 by owner decision

`refresh` sets `updated = fetched - inserted` from a job-count difference, so an
update of an existing row is not counted as an update when a new row is inserted
in the same source. On failure, `conn.rollback()` cannot undo jobs already
committed by earlier `insert_raw` calls in the same source.

**Closes when:** counts come from the insert path itself, and a failed source
leaves no half-written jobs.

### J-014 — UI is accepted but disliked
`ACCEPTED` for now, at the owner's request.

Templates and the single CSS file are independent of all logic, so a redesign
touches nothing else.

---

## Fixed

### J-022 — Settings held one provider and echoed the saved key — `FIXED` 2026-11-30
`config.toml` now holds a service registry with a per-service key and selected
model. Settings renders grouped free/paid pickers with paid entries disabled, a
`saved ····last4` / `set by environment` hint and no key values. Key checks use
metadata endpoints only; key, model and allowance lines use fixed safe labels,
never raw exception text, bodies, URLs or key material. A `busy (429)` model
cools down for 60 seconds, the router never falls through to a paid model, and
exhaustion uses the exact fixed sentence in a results banner. Saving reads the
stored config, not the env-merged view, so `JFINDER_*` keys are never written to
disk. Requirements are reused globally by `content_hash` across all jobs while
keeping the original `extracted_by` label.

**Closes when:** verified by `tests/test_config.py`, `tests/test_model_catalog.py`,
`tests/test_llm_adapters.py`, `tests/test_router.py`, `tests/test_store.py` and
`tests/test_web.py`. Live-provider behaviour is still unmeasured (J-012).

### J-013 — `GLOSSARY.md` did not exist — `FIXED` 2026-11-30
Created with the terms actually in use: source, requirement, verdict, flag,
location status, eligibility and failure reason. The agent docs no longer point
at a missing file.

### J-015 — Failed source reason was invisible — `FIXED` 2026-11-30
Source identity is explicit data on `Source` instead of a closure `__name__`.
`failure_reason` maps exceptions to fixed safe labels; the reason is stored in
`runs.reason` (with a guarded upgrade for existing databases) and rendered on
both the results and settings pages. Raw exception text and URLs are never kept.
Evidence: `test_failed_source_reason_is_recorded`,
`test_failed_source_reason_is_shipped_to_the_pages_without_the_key`, and the
key-leak assertion in `tests/test_sources.py`.

### J-018 — CI had never run on GitHub — `FIXED` 2026-11-30
Owner observed two green `CI` runs for `0027bb0` and `bea0a1f` on 2026-11-28.
The three checks (`lint`, `test`, `build`) are therefore available to branch
protection; the runs themselves were not reproducible from this session.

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

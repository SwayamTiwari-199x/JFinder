# PROTOCOL.md — how work moves through JFinder

This is the working agreement. It exists so that "done" means the same thing on
every stage, and so that nothing moves forward on a green feeling alone.

Read `RULE.md` first. It says what must never be broken. This file says how we
prove we did not break it. `STAGES.md` says where we are right now.

---

## The loop

Every stage, without exception, runs this loop:

```
1. DEFINE   write the stage's entry criteria and intended change
2. BUILD    make the smallest change that satisfies it
3. REVIEW   read the diff against RULE.md and the stage's intent
4. TEST     run the stage's gate commands, capture the output
5. GATE     pass or fail — no discussion, no "probably fine"
6. RECORD   update STAGES.md, ISSUES.md, KNOWLEDGE.md in the same commit
7. CONTINUE only then start the next stage
```

A red gate blocks the next stage. There is no override, no "I'll fix it in the
next stage", and no merging to `main` while red. If a stage cannot be finished,
it stays open in `ISSUES.md` with the reason, and the next stage is chosen only
if it does not depend on the open one.

**Review happens before test**, because a reviewer catches a wrong change that
tests would happily confirm. Tests prove the code does what it says; they do not
prove it says the right thing.

---

## Definitions

| Term | Meaning here |
|---|---|
| **Stage** | A coherent slice of work with its own gate, named S0–S9 in `STAGES.md`. |
| **DoR** (definition of ready) | What must be true before a stage starts. |
| **DoD** (definition of done) | What must be true before a stage is ticked. |
| **Gate** | The exact commands whose output decides pass or fail. |
| **Evidence** | A named test, script, command output, or file that proves a box. |
| **Red** | Any gate command failed, or a finding is unresolved. |

A checkbox in `STAGES.md` is only ticked when evidence is named beside it. An
unticked box means *not done*, never *probably done*.

---

## Local commands (the same ones CI runs)

```powershell
.venv\Scripts\python.exe -m ruff check .                                   # lint gate
.venv\Scripts\python.exe -m pytest --cov=jfinder --cov-fail-under=85        # test gate
.venv\Scripts\python.exe -m PyInstaller --noconfirm jfinder.spec            # build gate
.venv\Scripts\python.exe scripts\exe_smoke.py                               # release gate (manual, network)
```

`ruff`, `pytest-cov` and `PyInstaller` are pinned in `requirements-dev.txt`.
Install everything with `uv pip install --python .venv\Scripts\python.exe -r
requirements.txt -r requirements-dev.txt`. No dependency is added to make a gate
green without a commit message saying why.

CI runs the first three on every push and pull request to `main`. The fourth is
deliberately **not** in CI: it fetches real postings and `RULE.md` §9 says tests
never touch the network. It is a manual pre-release gate, run on the build that
will actually be shipped.

---

## Stage gates

For each stage: entry → work → review focus → gate → evidence → exit.

### S0 · Foundation
- **DoR:** repo exists on the personal remote; no secrets in tracked files.
- **Review:** config precedence, schema idempotence, gitignored files.
- **Gate:** `pytest tests/test_config.py tests/test_db.py`, `ruff check .`
- **Evidence:** named tests; `.env.example`, `config.example.toml`, `.gitignore`.
- **Exit:** all boxes in S0 ticked with evidence.

### S1 · Ingestion
- **DoR:** `RawJob`, `is_india`, `title_matches` already defined and tested.
- **Review:** only allowed endpoints (`RULE.md` §3); a failing source cannot kill the run; every pagination loop has a cap.
- **Gate:** `pytest tests/test_adapters.py tests/test_runner.py tests/test_adzuna.py tests/test_store.py` — all offline.
- **Evidence:** `httpx.MockTransport` tests, `test_workday_stops_at_max_pages`.
- **Exit:** adapters tested; unverified sources left unticked in `STAGES.md` with an issue ID.

### S2 · Extraction
- **DoR:** a rules result has a defined shape; LLM calls are gated on a key.
- **Review:** no crash on hostile text; LLM is never required; degree enum values match `REFERENCE.md`.
- **Gate:** `pytest tests/test_rules.py tests/test_skills.py tests/test_pdf.py tests/test_llm.py`.
- **Evidence:** `test_extract_never_raises_on_hostile_text` (22 strings).
- **Exit:** parser proven total; live-provider behaviour still recorded as unknown until verified.

### S3 · Matching
- **DoR:** requirements rows exist for every kept job.
- **Review:** `unclear` never becomes `eligible`; flags survive every filter; degree mismatch always visible.
- **Gate:** `pytest tests/test_match.py`.
- **Evidence:** verdict assertions in `tests/test_match.py`.
- **Exit:** rules in `RULE.md` §1 and §2 have a named test.

### S4 · UI
- **DoR:** matching layer stable.
- **Review:** no new outbound requests from templates; background refresh reports failures honestly.
- **Gate:** `pytest tests/test_web.py`, plus a manual click-through of `/profile`, `/paste`, `/demo`, `/refresh`.
- **Evidence:** web tests; manual notes in `STAGES.md`.
- **Exit:** all routes behave; owner acceptance is a separate, explicitly deferred box.

### S5 · Packaging
- **DoR:** full suite green.
- **Review:** bundled seed found from `_internal/`; no secrets copied into `dist/`.
- **Gate:** build, then `scripts/exe_smoke.py` on a **fresh copy** of `dist/JFinder`.
- **Evidence:** `SMOKE: PASS` with a nonzero fetch count and zero failed sources.
- **Exit:** the shipped artefact, not the source tree, has been exercised.

### S6 · Coverage (company list)
- **DoR:** adapter filters verified.
- **Review:** every shipped token was verified to have India internships; exclusions documented.
- **Gate:** `pytest tests/test_seed.py`, manual re-verification of the seed at release time.
- **Evidence:** `companies.seed.notes.md`, `companies.seed.toml`.
- **Exit:** only verified boards are shipped; unverified sources stay disabled and open.

### S7 · Governance
- **DoR:** the facts to record exist.
- **Review:** no claim in `KNOWLEDGE.md` lacks a verification; unknowns are not softened into "works".
- **Gate:** no *unexpected* dangling file references (runtime `config.toml` / `companies.toml` and the open `GLOSSARY.md` issue are expected); all seven documents present.
- **Evidence:** `RULE.md`, `REFERENCE.md`, `KNOWLEDGE.md`, `ISSUES.md`, `STAGES.md`.
- **Exit:** docs match code and the tracker of record is current.

### S8 · Release / user trial
- **DoR:** S0–S7 green, EXE smoke passed on the exact build being shipped.
- **Review:** no key, no card, no account needed; privacy text matches actual requests.
- **Gate:** one student outside the author installs and runs it; feedback recorded in `ISSUES.md`.
- **Evidence:** installation notes and dated feedback. **This gate is not automatable.**
- **Exit:** ticked only after a real person has used it.

### S9 · Process and CI
- **DoR:** this protocol exists and local gates are green.
- **Review:** CI commands are byte-for-byte the local commands; no gate is weakened to get green; branch protection status recorded honestly.
- **Gate:** local ruff + coverage + build, YAML parse check, then the first CI run on GitHub observed and recorded.
- **Evidence:** workflow files, PR template, observed Actions result.
- **Exit:** CI green on a pushed commit, and anything not yet observed is listed in `KNOWLEDGE.md` as unknown.

---

## Evidence rules

1. **Name the proof.** "Tests pass" is not evidence; "`94 passed` from `pytest -q` on 2026-11-28" is.
2. **Distinguish observed from inferred.** Live responses go in *known*. Documented-but-never-run behaviour goes in *unknown*.
3. **Keep failures.** A red run that was later fixed stays in `ISSUES.md` as a fixed item, so the next person knows why the guard exists.
4. **Gate the artefact, not just the source.** Unit tests passing while the EXE is broken happened twice (J-002, J-003). S5 exists because of that.
5. **No silent exceptions.** A skipped or failing source is recorded in `ISSUES.md`, never dropped from the report.

---

## Review checklist (used for every stage)

The reviewer reads the diff and answers:

- [ ] Does the change do what the stage said, and nothing more?
- [ ] Does it cross any rule in `RULE.md`? Name the rule if so.
- [ ] What input or failure mode is not covered by the gate tests?
- [ ] Does it change data already stored in `jfinder.db`? How is that recovered?
- [ ] Are the callers, tests, fixtures, config and docs that touch this change updated?
- [ ] Is the evidence for this stage named in `STAGES.md`?

If the answer to any of these is unclear, the stage is not ready to test.

---

## Rollback

- **Before a commit:** discard the change. Nothing to roll back.
- **After a commit, before a push:** `git revert <sha>` on a new commit; never rewrite `main`.
- **After a push:** `git revert <sha>` and push the revert, then reopen the stage in `ISSUES.md` with the failing gate output.
- **After a release:** revert the commit, rebuild the EXE, re-run `scripts/exe_smoke.py`, and mark the old artefact as superseded in `ISSUES.md`.
- **Schema changes:** this project has no migrations. Do not change the schema in place on a user's machine; add a compatibility path in the same commit or do not ship the change.

---

## What is not automated, on purpose

| Thing | Why |
|---|---|
| Real job-board fetches in CI | `RULE.md` §9: tests never touch the network; live results are timing-dependent. |
| Live LLM / Adzuna calls | Need a student's own key; none is stored in CI. |
| Real resume parsing | Needs real personal documents; not appropriate to upload to CI. |
| The first student trial | A human act. No tool can honestly tick S8. |
| Branch protection | Requires an admin action on GitHub; `gh` is the work account here, so it cannot be set from this directory without switching accounts. |

These are listed in `KNOWLEDGE.md` as unknowns until someone actually performs them.

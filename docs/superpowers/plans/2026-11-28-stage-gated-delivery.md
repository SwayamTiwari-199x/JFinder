# Stage-Gated Delivery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make JFinder's development process repeatable: a written protocol where every stage ends with review + automated tests before the next begins, backed by real CI on GitHub.

**Architecture:** `PROTOCOL.md` defines the stage gates and evidence rules. `pyproject.toml` holds the lint/test/coverage settings CI reads, so local commands and CI commands are identical. GitHub Actions runs those commands on every push and PR; a tag-triggered workflow builds and publishes the EXE. No product logic changes except mechanical lint fixes needed to make the gate green.

**Tech Stack:** Python 3.11, pytest, pytest-cov, ruff, PyInstaller, GitHub Actions (windows-latest), PowerShell.

**Spec:** `STAGES.md`, `RULE.md`, `ISSUES.md` (existing project governance docs), plus the user's request for a stage-wise protocol with review and test gates after each stage.

## Global Constraints

- Remote is `git@github.com-personal:SwayamTiwari-199x/JFinder.git`; never use `gh` in this directory (`RULE.md` §12).
- Tests never touch the network (`RULE.md` §9). The frozen smoke test is a manual release gate, not CI.
- Windows only; CI runs on `windows-latest`.
- Local interpreter is `.venv\Scripts\python.exe`; `python` on PATH is broken.
- Secrets stay gitignored. CI uses only the repo token, never a user key.
- No product behaviour changes: lint fixes must be mechanical.

## Review Focus

- **CI uses a dependency set that does not match local runs** → pin dev tools in `requirements-dev.txt` and have CI install `-r requirements.txt -r requirements-dev.txt`; verify locally with the same command.
- **A green CI lies because lint is not actually enforced** → run `ruff check .` with zero findings locally and make CI fail on any finding.
- **Coverage gate passes with too few assertions** → keep `--cov-fail-under=85` against the current 92%; do not lower it to make a red build green.
- **The EXE build breaks after a code change** → CI builds with PyInstaller and asserts the exe + bundled seed exist; the full smoke test stays a documented manual gate.
- **A workflow never runs because it was never pushed** → after push, check what GitHub reports; record unverified items in `KNOWLEDGE.md` rather than claiming they work.

---

### Task 1: Stage protocol

**Files:**
- Create: `PROTOCOL.md`
- Modify: `STAGES.md` (add S9, link protocol)

**Interfaces:**
- Consumes: existing stage IDs S0–S8 in `STAGES.md`.
- Produces: gate names used by `README.md`, PR template, and workflows.

- [ ] **Step 1: Write `PROTOCOL.md`** — define DoR, DoD, stage loop (build → review → test → gate → record), gate commands, evidence rules, rollback, and the rule that a red gate blocks the next stage.
- [ ] **Step 2: Link it from `STAGES.md`** and add the S9 process stage, ticked only for items with named evidence.
- [ ] **Step 3: Verify referenced files exist** with the doc-reference checker.
- [ ] **Step 4: Commit** `PROTOCOL.md STAGES.md`.

### Task 2: Make the gate executable locally

**Files:**
- Create: `pyproject.toml`, `requirements-dev.txt`
- Modify: 8 Python files for mechanical lint fixes

**Interfaces:**
- Consumes: 18 ruff findings at `line-length = 100`, 92% measured coverage, installed `ruff 0.17.6` / `pytest-cov 7.1.0` / `coverage 7.17.5` / `PyInstaller 6.22.3`.
- Produces: one command set used identically by a human and CI: `ruff check .`, `pytest --cov=jfinder`, PyInstaller build.

- [ ] **Step 1: Add config** — `pyproject.toml` with `[tool.ruff]` (line-length 100, select E/F/W/I), `[tool.pytest.ini_options]` (testpaths, strict markers), `[tool.coverage.run]` and `[tool.coverage.report]`; `requirements-dev.txt` pinning the dev tools.
- [ ] **Step 2: Apply safe ruff fixes** — `ruff check . --fix` for import order and unused imports.
- [ ] **Step 3: Fix the 14 remaining E501 lines** by wrapping only; no logic edits.
- [ ] **Step 4: Verify** — `ruff check .` → 0 findings; `pytest --cov=jfinder --cov-fail-under=85` → 94 pass, ≥85%.
- [ ] **Step 5: Commit** config + lint fixes.

### Task 3: CI on GitHub

**Files:**
- Create: `.github/workflows/ci.yml`, `.github/workflows/release.yml`, `.github/pull_request_template.md`

**Interfaces:**
- Consumes: commands from Task 2; `scripts/exe_smoke.py` as the manual release gate.
- Produces: status checks named `lint`, `test`, `build`; release artifact `JFinder.exe`.

- [ ] **Step 1: Write `ci.yml`** — push/PR on `main`, windows-latest, Python 3.11, install deps, run lint, test with coverage, build, assert exe + seed exist, upload artifact.
- [ ] **Step 2: Write `release.yml`** — on `v*` tag, same gates, then create a GitHub Release with the built folder zipped. Use `GITHUB_TOKEN`, no `gh`.
- [ ] **Step 3: Write PR template** with the stage gate checklist and evidence field.
- [ ] **Step 4: Validate YAML parses** locally with `python -c "import yaml; ..."`.
- [ ] **Step 5: Commit** workflow files.

### Task 4: Record state and hand off

**Files:**
- Modify: `README.md`, `REFERENCE.md`, `KNOWLEDGE.md`, `ISSUES.md`, `ISSUES` status for the new work
- No product code.

- [ ] **Step 1: Update docs** — link protocol and CI in README; add commands/workflows to REFERENCE; record CI-not-yet-run-on-GitHub as an unknown in KNOWLEDGE; note branch protection as an issue if it cannot be set without `gh`.
- [ ] **Step 2: Final verification** — ruff, pytest with coverage, PyInstaller rebuild, `scripts/exe_smoke.py`.
- [ ] **Step 3: Push all commits** and report exactly which stages are done and which remain.

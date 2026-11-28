## What stage is this?

<!-- S0 Foundation / S1 Ingestion / S2 Extraction / S3 Matching / S4 UI /
     S5 Packaging / S6 Coverage / S7 Governance / S8 Release / S9 Process -->

Stage:

## What changed, and why

## Local gates

- [ ] `python -m ruff check .` — clean
- [ ] `python -m pytest --cov=jfinder --cov-fail-under=85` — green
- [ ] Build gate (if packaging changed): PyInstaller build + `scripts/exe_smoke.py` on a fresh copy
- [ ] CI status checks are green

## Review (`PROTOCOL.md`)

- [ ] The change does what the stage said, and nothing more
- [ ] No rule in `RULE.md` is crossed — if one is, name it and explain
- [ ] Untested input or failure modes are listed below
- [ ] Callers, tests, fixtures, config and docs affected by this change are updated
- [ ] Data already in `jfinder.db` survives, or a recovery path is described
- [ ] Rollback is described below

## Evidence

<!-- Name the exact command + result, e.g. "94 passed, 92% coverage, 2026-11-28".
     "Tests pass" is not evidence. -->

## Remaining / rollback

# RULE.md — rules that are never crossed

Hard constraints for JFinder. These are not preferences. If a change requires
breaking one of them, stop and get the rule changed explicitly first.

Every rule below exists because breaking it causes a specific harm named next to it.

---

## 1. Never silently eligible

A job is shown as **Eligible** only when every requirement was read *and* the
student meets all of them. If a requirement is unknown, the verdict is
`unclear`, never `eligible`.

**Harm if broken:** a student spends an evening applying to something they were
never eligible for, and stops trusting the tool.

**Where:** `jfinder/match.py` → `evaluate`. The `unclear` branch is not optional.

## 2. Never hide a mismatch

A degree or batch mismatch is always attached as a flag and always visible, even
when the job is filtered out for location. Filters may reorder or group; they may
not discard a reason.

**Harm if broken:** the tool becomes a list that looks authoritative while
quietly omitting the thing the student needed to know.

**Where:** `Verdict.flags` is retained through every path in `_results`.

## 3. No scraping

Only these may be fetched:

- public ATS JSON endpoints (`boards-api.greenhouse.io`, `api.lever.co`, `myworkdayjobs.com/wday/cxs`)
- Adzuna's licensed API, only with the user's own keys
- the LLM provider the user configured

Never LinkedIn, Indeed, Internshala, Naukri, Cutshort, or any page that renders
listings in HTML and forbids automated access.

**Harm if broken:** the project's whole reason for existing — a legal, free tool
a student can actually run — is gone.

**Where:** `jfinder/ingest/*` only. No other module performs outbound HTTP.

## 4. Works with zero keys

A fresh install with no API key must still find jobs and read requirements using
rules alone. The LLM is an upgrade, never a requirement.

**Harm if broken:** the ₹0 promise dies; the app becomes unusable for the
students it was built for.

**Where:** `jfinder/extract/rules.py` is the default path. `LLMClient.enabled`
gates every LLM call.

## 5. ₹0, no card, no account

No paid service, no trial requiring a card, no signup for the user, no server of
ours, no telemetry.

**Harm if broken:** the target user cannot run it at all.

## 6. Never commit secrets

`config.toml`, `.env` and `jfinder.db` stay gitignored. Ship `.env.example` and
`config.example.toml` instead.

**Harm if broken:** a student's API key is published in a public repo.

## 7. Local-first, single profile

One SQLite file beside the app, one profile (`profile.id = 1`), no accounts, no
sync. Data never leaves the machine except the outbound requests in rule 3.

**Harm if broken:** resume data — a student's most personal document — ends up
somewhere they did not agree to.

## 8. India + remote only

Every kept job has an India location or is remote. No visa or work-authorisation
logic; it is out of scope, not forgotten.

**Where:** `jfinder/ingest/normalize.py` → `is_india`, applied in every adapter.

## 9. Tests never touch the network

Adapters are tested against fixtures and `httpx.MockTransport`. A test that needs
the internet is not a test.

**Harm if broken:** CI and any offline user see red for reasons unrelated to code.

## 10. A failing source must not kill the run

One broken board is skipped and recorded; the refresh continues. But it must be
*recorded* — a silent failure is a bug. See `ISSUES.md`.

**Harm if broken:** one dead board hides every working one (this actually
happened — see `ISSUES.md` J-002).

## 11. Untrusted text may not raise

Job descriptions and resume text are hostile input. Parsing them must never throw
and take a whole board down with it.

**Harm if broken:** exactly J-002.

**Where:** `jfinder/extract/rules.py`, covered by
`test_extract_never_raises_on_hostile_text`.

## 12. `gh` is the work account — do not use it here

The repo pushes with the `github.com-personal` SSH alias. `gh` is authenticated
as `TZM-Swayam`, a different account. Never run `gh repo`, `gh issue` or `gh pr`
in this directory until it is switched.

**Harm if broken:** issues and PRs land in the employer's account.

---

## Changing a rule

Rules change by editing this file in the same commit as the code that needs the
change, with the harm re-stated. A rule that is silently ignored is worse than no
rule, because it teaches everyone to ignore this file.

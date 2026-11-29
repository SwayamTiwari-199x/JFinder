# JFinder — Multi-service model layer design

Date: 2026-11-30
Status: approved by the user on 2026-11-30
Audience: a builder with this repo open. This is a design, not a standalone brief.

## 1. Intent

Let a student register several LLM services, pick a free model from a searchable, grouped list,
and see honest status: bad key, unavailable model, and remaining allowance where the provider
actually exposes it.

The app must stay ₹0 by default. Automatic selection only uses models marked free. When every
available free model is out of allowance, JFinder shows a clear error and never quietly moves to
a paid model.

This change also stops spending LLM tokens to re-extract requirements for postings whose text did
not change.

## 2. Scope

In scope:

- Multiple registered services: Groq, Gemini, OpenRouter, Anthropic, custom OpenAI-compatible.
- Searchable service picker, searchable model picker, models grouped under their service.
- Free / paid badges on every model.
- Cheap key checks that do not generate tokens.
- Fixed status labels derived from HTTP status codes and documented provider headers only.
- Safe free-only fallback with an explicit "tokens have run out" error.
- One thin native Anthropic adapter; all other services reuse the existing OpenAI-compatible
  `/chat/completions` path.
- Local model catalog with a manual "refresh models" action; no live pricing fetch.
- Reuse stored requirements when a posting's extracted text is unchanged.
- Never echo saved keys back into the browser.

Out of scope:

- Live price scraping, billing dashboards, auto top-up, account creation, hosted state.
- Automatic use of paid models.
- Alerts, auto-apply, cover letters, resume rewriting, scheduling.
- Any new JS framework or runtime dependency.

## 3. Decisions already made

| Decision | Choice |
|---|---|
| Provider transport | One OpenAI-compatible adapter for Groq, Gemini, OpenRouter and custom services |
| Anthropic | One separate native Messages adapter; no attempt to force it through OpenAI compatibility |
| Free-only guarantee | Automatic fallback is restricted to free models; paid models need explicit user choice |
| Default model | Lowest local catalog rank among free models, then service order; no live pricing lookup |
| Status labels | Fixed labels only; never raw exception text, URLs, response bodies or key material |
| Token counts | Show only values exposed by the provider; otherwise `unknown` |
| Key check | `GET` model/key metadata endpoint, no completion call, no token spend |
| Model catalog | Bundled `model_catalog.toml`; manual refresh from provider model lists; pricing fields ignored |
| Requirement reuse | Store a hash of extraction input; skip LLM work when unchanged |
| Existing tests | Keep all current test intents; two contracts change; add focused tests |

## 4. Verified provider facts

These are the only provider facts the design relies on.

- **OpenRouter** `GET /api/v1/models` is a public catalog; `GET /api/v1/models/user` is key-scoped.
  Free variants are identified locally by IDs ending in `:free`. `pricing.prompt: "0"` is a
  catalog field, but this app does not fetch or store pricing. `GET /api/v1/key` returns
  `data.free_model_daily_requests.remaining`, which is a **request** count, not tokens. It also
  returns `limit_remaining` credits; credits are not shown as tokens. A `429` for free models may
  carry `X-RateLimit-Remaining`. Sources: OpenRouter Models API and Limits docs.
- **Groq** sends `x-ratelimit-remaining-tokens` and `x-ratelimit-remaining-requests` response
  headers; `429` means a limit was hit. Source: Groq Rate Limits docs.
- **Anthropic** native Messages API is `POST /v1/messages`, requires `max_tokens`, takes `system`
  as a top-level field, uses `Authorization: Bearer` and `anthropic-version` headers, and returns
  text at `content[0].text`. It has no OpenAI-style `response_format` guarantee. `GET /v1/models` is a
  cheap key check. Rate-limit headers include `anthropic-ratelimit-tokens-remaining`,
  `anthropic-ratelimit-input-tokens-remaining` and `anthropic-ratelimit-output-tokens-remaining`.
  Anthropic has no free tier in this app's catalog. Sources: Anthropic Messages, Models List and
  Rate Limits docs.
- **Gemini** supports OpenAI compatibility at
  `https://generativelanguage.googleapis.com/v1beta/openai/` and exposes `/v1beta/openai/models`.
  No documented remaining-token response header is used here, so token status is `unknown`.
  Source: Gemini OpenAI compatibility docs.
- **Custom OpenAI-compatible** services use `{base_url}/models` for a best-effort key check. If
  that endpoint is absent, key status is `not checked`, not `invalid key`.

## 5. Architecture

### 5.1 Files

```text
jfinder/
  config.py              # service registry, legacy config migration, env overrides
  model_catalog.py       # bundled catalog, free classification, status parsing
  llm/
    adapters.py          # OpenAICompatibleAdapter, AnthropicAdapter
    router.py            # free-only selection, fallback, fixed errors
  extract/llm.py         # prompts and parsing; uses the router instead of a direct HTTP client
  app.py                 # Settings routes, status display, no key echo
  templates/setup.html   # service/model pickers, badges, status lines
  db.py                  # requirements.content_hash migration
  ingest/store.py        # skip extraction when content hash is unchanged
jfinder/model_catalog.toml  # bundled service/model metadata, no prices
```

Keep `parse_resume`, `extract_with_llm` and `extract_requirements` as the public extraction API.
Only the transport behind `LLMClient.complete_json` changes.

### 5.2 Service registry

`config.toml` gains a service list while old top-level LLM fields remain readable:

```toml
default_city = "Mumbai"
adzuna_app_id = ""
adzuna_app_key = ""

[[services]]
id = "groq"
kind = "openai"
label = "Groq"
base_url = "https://api.groq.com/openai/v1"
api_key = ""
selected_model = "openai/gpt-oss-20b"
allow_paid = false
key_state = "not checked"
checked_at = ""

[[services]]
id = "openrouter"
kind = "openai"
label = "OpenRouter"
base_url = "https://openrouter.ai/api/v1"
api_key = ""
selected_model = ""
allow_paid = false
key_state = "not checked"
checked_at = ""
```

Rules:

- A config with legacy `llm_provider`, `llm_base_url`, `llm_model`, `llm_api_key` is migrated in
  memory to one `[[services]]` entry on first load and rewritten on the next save.
- `JFINDER_LLM_API_KEY` and `JFINDER_LLM_MODEL` target the default (migrated Groq) service.
  `JFINDER_GROQ_API_KEY`, `JFINDER_GEMINI_API_KEY`, `JFINDER_OPENROUTER_API_KEY` and
  `JFINDER_ANTHROPIC_API_KEY` target that service by id. All override the matching stored value for
  the process only.
- Env-sourced values are never written to `config.toml`: Save writes stored values, not the
  effective env-overridden ones. A key set by env shows as `set by environment`.
- Removing a service is an explicit user action and deletes its stored key.
- `allow_paid` is per service and defaults to `false`. It must be checked deliberately in the UI;
  the router never sets it.

### 5.3 Local catalog

`model_catalog.toml` ships with service definitions and model IDs. Each service has:

- `id`, `label`, `kind`, `base_url`, `models_path`, `key_check_path`.
- `models`: list of `{ id, label, free, rank }`.

`free` is computed locally:

- OpenRouter IDs ending in `:free` → free.
- Catalog entries explicitly marked free (Groq and Gemini known free IDs) → free.
- Everything else → paid. Anthropic models are paid.
- Custom service models default to paid; v1 has no UI to mark them free.
- `-1` or unknown price-like values are never treated as cheapest; no prices are stored.

`rank` is a local preference only. Lower means preferred. No live price lookup happens on app
start, Settings load, or fallback.

The "Refresh models" button calls a model-list endpoint for IDs only: `/models/user` for
OpenRouter, `/models` for the others. It always merges new IDs into the in-memory service list as
`free = false` unless they match a local free rule. It stores no prices. Removing a model stays an
explicit user action.

### 5.4 Adapters

`OpenAICompatibleAdapter`:

- Reuses the current payload shape: `model`, `temperature: 0`, `response_format: json_object`,
  `messages`.
- Adds `Authorization: Bearer <key>` when a key exists.
- If a provider rejects `response_format` with `400`, retry once without that field; parse the
  returned text as JSON either way.
- Parses `choices[0].message.content`.

`AnthropicAdapter`:

- `POST {base_url}/v1/messages` with `Authorization: Bearer`, `anthropic-version`, `content-type`.
- Body: `model`, `max_tokens`, `temperature: 0`, top-level `system`, `messages`.
- Parses `content[0].text`; retries once if the text is not valid JSON.
- Never sends `response_format`.

Both adapters return `dict` or raise a domain error carrying a fixed label. They never expose the
raw response body or request URL.

### 5.5 Router and fallback

`LLMClient.complete_json(system, user)` delegates to the router.

Candidate order:

1. Selected model, if free and not marked out/unavailable.
2. Other free models from the same service, by catalog rank.
3. Other registered services' free models, by service order then catalog rank.

`allow_paid` is per service. Paid models are candidates only when that service has
`allow_paid = true` **and** the user picked that model explicitly. They are never part of automatic
fallback. A paid call always renders a visible `paid` badge in Settings before use. Anthropic has
no free models, so it never participates in free fallback.

Per-call handling:

| Result | Router action |
|---|---|
| success | update ephemeral token status from headers, return JSON |
| `401` / `403` | mark service `invalid key`, skip service |
| `404` on a model call | mark `model unavailable`, skip model |
| `429` | mark model `busy (429)`, start a short cooldown, try the next free model |
| `5xx` | fixed `server error (<status>)`, skip model |
| other HTTP error | fixed `http error (<status>)`, skip model |
| timeout / network error | fixed `timed out` / `network error`, skip model |
| bad JSON after retry | fixed `bad response`, skip model |

A `429` is a temporary `busy (429)` state with an in-memory cooldown (60 seconds), not permanent
exhaustion. A model is marked `tokens out` only when a provider header explicitly reports zero
remaining. Both states skip the model while active; both clear after the cooldown and are
re-evaluated on the next call, so a short rate-limit burst never disables free models for the whole
session.

If no free model remains and every free model is still cooling down or out:

- Raise `FreeTokensExhausted` with the fixed message below. Do not call any paid adapter.
- UI message: **"Free tokens have run out. JFinder did not switch to a paid model. Add another
  free key or try again later."**
- During refresh, `insert_raw` catches this error, keeps the job with rules-only requirements and
  sets a refresh-scoped flag that the results page renders as that same banner. The runner's broad
  exception handler never sees it, so the source is not failed and its jobs are not rolled back.
- During resume upload or paste, show the message inline; do not discard the user's input.

## 6. Status display

Status is derived from key checks and returned response headers. No raw provider text is rendered.

Allowed labels:

- Key: `not checked`, `valid`, `invalid key`, `busy (429)`, `network error`, `timed out`,
  `http error (<status>)`.
- Model: `available`, `model unavailable`, `busy (429)`, `tokens out`, `tokens unknown`.
- Allowance: `n tokens left`, `n free requests left`, `tokens unknown`.

Render one key status, one current model status, and at most one allowance line. Precedence:
`invalid key` > `model unavailable` > `busy (429)` > `tokens out` > `tokens unknown`. Show an
allowance only when key status is `valid` and the provider supplied a value.

Examples:

- `Groq — key valid · openai/gpt-oss-20b free · 17,998 tokens left`
- `OpenRouter — key valid · 41 free requests left today`
- `Gemini — key valid · tokens unknown`
- `Anthropic — key valid · paid · tokens unknown`
- `Custom — key not checked · tokens unknown`

Token numbers are ephemeral and shown only after a key check or a real model call. They are not
written to config as facts. OpenRouter credits are never labelled as tokens.

## 7. Cheap key check

On save or "Check keys", call only metadata endpoints:

| Service | Endpoint | Auth |
|---|---|---|
| Groq | `GET {base_url}/models` | `Authorization: Bearer` |
| Gemini | `GET .../v1beta/openai/models` | `Authorization: Bearer` |
| OpenRouter | `GET {base_url}/key` | `Authorization: Bearer` |
| Anthropic | `GET {base_url}/v1/models` | `Authorization: Bearer`, `anthropic-version` |
| Custom | `GET {base_url}/models` | `Authorization: Bearer`, best effort |

Map `2xx` → `valid`, `401/403` → `invalid key`, `429` → `busy (429)`, `404/405` on custom →
`not checked`, other status → `http error (<status>)`. No completion payload is sent. A failed
check does not prevent saving the config.

Key fields render empty with a hint such as `saved ·····ast4` or `set by environment`. The full
value is never placed in `value` and never included in an error message.

## 8. Settings UI

The Language model panel becomes:

1. **Registered services** list: label, kind, key status, allowance status, free model count,
   `Refresh models`, `Check key`, `Remove`.
2. **Add service**: searchable field backed by the local catalog; custom option asks for base URL
   and kind.
3. **Default model**: search field plus a grouped `<select>` using `<optgroup label="Groq">` etc.
   Options show `free` or `paid`. Vanilla JS filters options by the search text; no framework.
4. **Status/error area**: fixed labels only, including the free-tokens-exhausted banner.
5. Existing Adzuna and default-city fields stay in the same panel.

The exact combobox styling is left to the builder. It must remain keyboard usable and degrade to a
plain grouped `<select>` if JS is unavailable.

## 9. Requirement reuse

`requirements` gains `content_hash TEXT NOT NULL DEFAULT ''` with a guarded migration, matching
the existing `runs.reason` pattern.

`insert_raw` computes `sha256(title + "\n" + description)` over the exact two strings, with no
whitespace normalisation; empty values hash as empty strings.

Add an index on `requirements.content_hash`. Before calling `extract_requirements`, look up that
hash across all jobs:

- if any requirements row has the same hash, copy that whole row for this job and make no LLM call.
  Keep its `extracted_by` value unchanged so provenance stays honest;
- otherwise extract, upsert requirements with the new hash and the extractor that ran.

The lookup is global, not per job, so identical text from two ATS feeds never spends tokens twice.
Rules still run locally; the skip only avoids LLM calls when rules would otherwise ask the LLM for
gaps.

## 10. Tests

Keep every current test's intent. Update only the two whose contracts intentionally change:
`test_bad_key_raises_with_status` now expects a fixed-label domain error instead of
`httpx.HTTPStatusError`, and `test_settings_save_adzuna_keys` posts the new Settings form. The
`/setup/llm` route is not kept as a compatibility endpoint.

- Legacy config migrates to one service; env override wins without rewriting config.
- `/setup` HTML never contains the saved key; password field has no value attribute with the key.
- Service picker includes catalog services; model picker has optgroups; free/paid badges render.
- Key check calls the correct metadata endpoint and never posts `/chat/completions` or
  `/v1/messages`.
- HTTP `401`, `403`, `429`, `404`, `5xx` map to fixed labels; raw body, URL and key never appear.
- Router tries the next free model on `429`; a `429` shows `busy (429)` and only becomes
  `FreeTokensExhausted` after the cooldown with all free models still limited, with no paid adapter
  called and the exact exhaustion message raised.
- Env-sourced key/model are never written to `config.toml` on Save.
- Anthropic adapter sends native headers/body and parses `content[0].text`.
- Identical text from two different jobs reuses stored requirements once, preserving
  `extracted_by`; changed description triggers extraction again.
- Full gates: `ruff check .`, `pytest --cov=jfinder --cov-fail-under=85 -q`, and the existing
  PyInstaller build command from CI.
- No CI test uses a live key or live provider call.

## 11. Risks

| Risk | Mitigation |
|---|---|
| Provider model lists change often | Ship a small catalog; manual refresh merges IDs; free rule is local and conservative |
| Header names or fields change | Allowlisted parsers; anything unrecognised becomes `unknown` |
| Paid key accidentally used | Free-only router; paid requires explicit per-service opt-in and selected model |
| Key appears in logs or HTML | No raw error strings, no URLs in errors, empty password fields, last-4 hint only |
| Free exhaustion during refresh | Catch inside storage, keep jobs with rules-only requirements, refresh-scoped banner; no paid fallback |
| Old config or DB breaks | In-memory service migration plus guarded `content_hash` column |
| Anthropic request shape drifts | Keep the adapter to one endpoint and one response field; test it with a mocked response |

## 12. Left to the builder

- Seed only the already configured free IDs: Groq `openai/gpt-oss-20b` and Gemini
  `gemini-2.0-flash`. OpenRouter uses the `:free` rule; Anthropic is paid with no pinned IDs.
- Vanilla JS implementation of the filtered grouped picker.
- Field names for ephemeral status objects in `app.state`, as long as templates receive only fixed
  labels.

## 13. Sources

- https://openrouter.ai/docs/api-reference/list-available-models
- https://openrouter.ai/docs/api-reference/limits
- https://platform.claude.com/docs/en/api/messages
- https://platform.claude.com/docs/en/api/models-list
- https://platform.claude.com/docs/en/api/rate-limits
- https://ai.google.dev/gemini-api/docs/openai
- https://ai.google.dev/gemini-api/docs/rate-limits
- https://console.groq.com/docs/rate-limits

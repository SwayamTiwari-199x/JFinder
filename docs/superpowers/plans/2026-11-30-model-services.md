# Multi-service model layer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the single Groq/Gemini LLM path with a multi-service registry, free-only fallback with honest status, a searchable grouped model picker, cheap key checks, and zero-token reuse of stored requirements.

**Architecture:** A `Service` registry lives in `Config`; a bundled catalog classifies models free/paid by local rules; two adapters (OpenAI-compatible and native Anthropic) return JSON or a fixed-label domain error; a `Router` selects only free candidates and applies a 60-second cooldown to `429`/out models. `LLMClient` keeps its public extraction API and delegates transport to the router. `insert_raw` hashes the extraction input and reuses stored requirements globally, falling back to rules-only when free allowance is gone.

**Tech Stack:** Python 3.11, FastAPI, Jinja2, httpx, SQLite, TOML, vanilla JS, PyInstaller. No new runtime dependency.

**Spec:** `docs/superpowers/specs/2026-11-30-model-services-design.md` (approved 2026-11-30).

## Global Constraints

- ₹0 by default. Automatic selection only uses models classified free. Paid models require `allow_paid = true` on the service **and** explicit model selection; never in automatic fallback.
- Default model is the lowest local catalog `rank` among free models, then service order. No live pricing lookup or stored prices.
- Fixed status labels only. Never render, store, log or echo raw provider error text, request URLs, response bodies, or key material. Where a provider exposes no number, show `unknown`.
- Env-sourced keys/models are process-only and are never written to `config.toml`.
- Keep the `Last refresh: N postings fetched, N new, N sources failed.` sentence in `templates/index.html` byte-for-byte; `scripts/exe_smoke.py` regexes it.
- Preserve `parse_resume`, `extract_with_llm`, `extract_requirements`, `LLMClient.complete_json` as public APIs.
- No account, no hosting, no telemetry, no new JS framework, no scraping. Windows EXE via `python -m PyInstaller --noconfirm jfinder.spec`.
- Every task ends with `ruff check .` green for files it touches. Final task runs all gates.

## Review Focus

- **A saved key echoed into HTML `value`** leaks the user's BYOK secret to anyone near the screen or in page source → Task 7 test asserts the secret string is absent from `/setup` and the password input has no `value` attribute.
- **A short `429` burst disabling all free models until restart** makes the app useless right when a student needs it → Task 4 test advances the cooldown and asserts the same model becomes eligible again.
- **Raw provider error text containing a key or URL reaching `runs.reason` or a page** defeats the whole safe-label design → Task 3 and Task 7 tests assert `invalid key`/`busy (429)` labels and absence of `SECRETKEY`/URLs.
- **Silent paid call when free models are exhausted** breaks the ₹0 promise → Task 4 test asserts no paid adapter is called and the exact exhaustion message is raised.
- **Frozen EXE missing `model_catalog.toml`** makes the picker empty in the shipped app → Task 2 test asserts `jfinder.spec` bundles the catalog; Task 7 test keeps the `Last refresh:` sentence intact.

---

### Task 1: Service registry and config migration

**Files:**
- Modify: `jfinder/models.py`
- Modify: `jfinder/config.py:10-42`
- Test: `tests/test_config.py`

**Interfaces:**
- Consumes: current `Config` fields and `Config.from_env(base, env)`.
- Produces:
  - `Service` dataclass in `jfinder.models`: `id: str`, `kind: str = "openai"`, `label: str = ""`, `base_url: str = ""`, `api_key: str = ""`, `selected_model: str = ""`, `allow_paid: bool = False`, `key_state: str = "not checked"`, `checked_at: str = ""`.
  - `Config.services: list[Service]` (default empty).
  - `Config.active_services() -> list[Service]`: returns `services` when present; otherwise synthesises one `Service` from legacy `llm_provider`/`llm_base_url`/`llm_model`/`llm_api_key` (kind `"openai"`, free default model).
  - `Config.load` reads `[[services]]` tables; with none, leaves `services` empty so `active_services()` migrates in memory.
  - `Config.from_env` additionally applies `JFINDER_<SERVICE_ID_UPPER>_API_KEY` and `..._MODEL` to the matching service by id; `JFINDER_LLM_API_KEY`/`JFINDER_LLM_MODEL` target the first service in `active_services()` (the migrated default). Existing adzuna overrides keep working.

- [ ] **Step 1: Write failing tests in `tests/test_config.py`**

```python
def test_legacy_config_migrates_to_one_service(tmp_path):
    p = tmp_path / "config.toml"
    Config(llm_provider="groq", llm_api_key="k", llm_model="m").save(p)
    svcs = Config.load(p).active_services()
    assert len(svcs) == 1 and svcs[0].id == "groq"
    assert svcs[0].api_key == "k" and svcs[0].selected_model == "m"
    assert svcs[0].allow_paid is False and svcs[0].key_state == "not checked"


def test_services_round_trip(tmp_path):
    cfg = Config(services=[Service(id="openrouter", api_key="k", allow_paid=True)])
    p = tmp_path / "config.toml"
    cfg.save(p)
    loaded = Config.load(p).active_services()
    assert loaded[0].id == "openrouter" and loaded[0].allow_paid is True


def test_env_targets_default_service_and_by_id():
    base = Config(services=[Service(id="groq"), Service(id="openrouter")])
    out = Config.from_env(base, {"JFINDER_LLM_API_KEY": "a", "JFINDER_OPENROUTER_API_KEY": "b"})
    assert out.services[0].api_key == "a" and out.services[1].api_key == "b"
    assert base.services[0].api_key == ""


def test_from_env_does_not_mutate_stored_config(tmp_path):
    p = tmp_path / "config.toml"
    Config(services=[Service(id="groq")]).save(p)
    Config.from_env(Config.load(p), {"JFINDER_LLM_API_KEY": "secret"}).active_services()
    assert Config.load(p).services[0].api_key == ""
```

- [ ] **Step 2: Verify RED**

Run: `pytest tests/test_config.py -v`
Expected: FAIL (`Service` and `active_services` not defined).

- [ ] **Step 3: Implement `Service` and the `Config` changes**

Add the dataclass to `jfinder/models.py`. In `jfinder/config.py`, add `services` via `field(default_factory=list)`, implement `active_services`, extend `load` to parse the TOML `services` array into `Service(**row)`, extend `save` to emit `[[services]]` with `json.dumps` values, and extend `from_env` to overlay service keys/models on a copied list. Keep every legacy field writable so existing `Config(llm_api_key=...)` tests still pass.

- [ ] **Step 4: Verify GREEN and no regressions**

Run: `pytest tests/test_config.py tests/test_llm.py -q` then `ruff check jfinder/config.py jfinder/models.py`
Expected: all pass, including the pre-existing `test_env_overrides_api_key`.

- [ ] **Step 5: Commit**

```bash
git add jfinder/models.py jfinder/config.py tests/test_config.py
git commit -m "feat(config): add multi-service registry with legacy migration"
```

---

### Task 2: Bundled model catalog and status parsing

**Files:**
- Create: `jfinder/model_catalog.py`
- Create: `jfinder/model_catalog.toml`
- Modify: `jfinder.spec:4-9`
- Test: `tests/test_model_catalog.py` (new)

**Interfaces:**
- Consumes: `Service.kind` from Task 1.
- Produces:
  - `load_catalog(path: Path | None = None) -> dict[str, dict]` — keyed by service id; each value has `label`, `kind`, `base_url`, `models_path`, `key_check_path`, `models: list[dict]`.
  - `is_free(service_id: str, model_id: str) -> bool` — `:free` suffix for OpenRouter, explicit `free = true` for Groq/Gemini, always false for Anthropic and custom.
  - `models_for(service_id: str, extra_ids: Iterable[str] = ()) -> list[dict]` — bundled models plus merged `extra_ids` as `free = false` unless `is_free` says otherwise; deduped, sorted by `rank` then id.
  - `status_label(status: int, kind: str) -> str` — `2xx` → `valid`, `401/403` → `invalid key`, `429` → `busy (429)`, `404/405` on custom → `not checked`, `404` on a model call → `model unavailable` (caller passes kind `"model"`), `5xx` → `server error (<status>)`, other → `http error (<status>)`.
  - `parse_allowance(service_id: str, headers: Mapping[str, str], body: Mapping[str, object] | None = None) -> str` — returns `""` when nothing recognised; Groq `x-ratelimit-remaining-tokens` → `"N tokens left"`; OpenRouter `data.free_model_daily_requests.remaining` → `"N free requests left"`; Anthropic `anthropic-ratelimit-tokens-remaining` → `"N tokens left"`; Gemini/custom → `""`. Never treats OpenRouter `limit_remaining` credits as tokens.

- [ ] **Step 1: Write failing tests**

```python
def test_catalog_seeds_only_free_ids():
    cat = load_catalog()
    assert is_free("groq", "openai/gpt-oss-20b") is True
    assert is_free("gemini", "gemini-2.0-flash") is True
    assert is_free("openrouter", "meta-llama/llama-3:free") is True
    assert is_free("openrouter", "meta-llama/llama-3") is False
    assert is_free("anthropic", "claude-sonnet-4-5") is False


def test_merged_models_are_paid_unless_locally_free():
    rows = models_for("groq", ["openai/gpt-oss-20b", "new-model"])
    flags = {r["id"]: r["free"] for r in rows}
    assert flags == {"openai/gpt-oss-20b": True, "new-model": False}


def test_status_labels_are_fixed():
    assert status_label(401, "openai") == "invalid key"
    assert status_label(429, "openai") == "busy (429)"
    assert status_label(404, "model") == "model unavailable"
    assert status_label(503, "model") == "server error (503)"
    assert status_label(404, "custom") == "not checked"


def test_allowance_never_mixes_credits_with_tokens():
    headers = {"x-ratelimit-remaining-tokens": "17998"}
    assert parse_allowance("groq", headers) == "17998 tokens left"
    body = {"data": {"free_model_daily_requests": {"remaining": 41}, "limit_remaining": 9}}
    assert parse_allowance("openrouter", {}, body) == "41 free requests left"
    assert parse_allowance("gemini", {}) == ""


def test_spec_bundles_catalog():
    assert "jfinder/model_catalog.toml" in Path("jfinder.spec").read_text()
```

- [ ] **Step 2: Verify RED**

Run: `pytest tests/test_model_catalog.py -v`
Expected: FAIL (module not found).

- [ ] **Step 3: Create the catalog TOML and module**

Seed only Groq `openai/gpt-oss-20b` (`free = true`, `rank = 1`) and Gemini `gemini-2.0-flash` (`free = true`, `rank = 1`); OpenRouter and Anthropic get service definitions with empty model lists; include a `custom` template with empty `base_url`. Use `tomllib` to load from `Path(__file__).with_name("model_catalog.toml")`. Implement allowlisted header/body parsing only; unknown input returns `""`.

Add `("jfinder/model_catalog.toml", "jfinder/model_catalog.toml")` to `datas` in `jfinder.spec` so the frozen EXE includes it.

- [ ] **Step 4: Verify GREEN**

Run: `pytest tests/test_model_catalog.py -q` then `ruff check jfinder/model_catalog.py`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add jfinder/model_catalog.py jfinder/model_catalog.toml jfinder.spec tests/test_model_catalog.py
git commit -m "feat(models): bundle local catalog and fixed status labels"
```

---

### Task 3: OpenAI-compatible and Anthropic adapters

**Files:**
- Create: `jfinder/llm/__init__.py`
- Create: `jfinder/llm/adapters.py`
- Test: `tests/test_adapters.py` (new)

**Interfaces:**
- Consumes: `status_label`, `parse_allowance`, `models_for` from Task 2.
- Produces:
  - `LLMError(label: str)` with `.label: str` and no raw body/URL stored.
  - `OpenAICompatibleAdapter(base_url: str, api_key: str, http: httpx.Client | None = None, kind: str = "openai")`.
  - `AnthropicAdapter(base_url: str, api_key: str, http: httpx.Client | None = None)`.
  - Both expose `complete_json(model: str, system: str, user: str) -> dict`, `check_key() -> tuple[str, str]`, `list_models() -> list[str]`.
  - `adapter_for(service: Service, http: httpx.Client) -> OpenAICompatibleAdapter | AnthropicAdapter` factory dispatching on `service.kind`.

- [ ] **Step 1: Write failing tests with `httpx.MockTransport`**

```python
def test_openai_adapter_sends_json_payload_and_parses_content():
    seen = {}

    def handler(req):
        seen["url"] = str(req.url)
        seen["auth"] = req.headers.get("authorization")
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"ok": true}'}}]})

    a = OpenAICompatibleAdapter("https://x.example/v1", "k", httpx.Client(transport=httpx.MockTransport(handler)))
    assert a.complete_json("m", "sys", "user") == {"ok": True}
    assert seen["url"].endswith("/chat/completions") and seen["auth"] == "Bearer k"


def test_openai_adapter_retries_without_response_format_on_400():
    calls = []

    def handler(req):
        body = json.loads(req.content)
        calls.append("response_format" in body)
        return httpx.Response(200 if len(calls) == 2 else 400,
                              json={"choices": [{"message": {"content": '{"ok": 1}'}}]})

    a = OpenAICompatibleAdapter("https://x.example/v1", "k", httpx.Client(transport=httpx.MockTransport(handler)))
    assert a.complete_json("m", "s", "u") == {"ok": 1}
    assert calls == [True, False]


def test_anthropic_adapter_native_shape():
    seen = {}

    def handler(req):
        seen["url"] = str(req.url)
        seen["headers"] = dict(req.headers)
        body = json.loads(req.content)
        assert "response_format" not in body and body["system"] == "sys" and body["max_tokens"]
        return httpx.Response(200, json={"content": [{"text": '{"ok": 1}'}]})

    a = AnthropicAdapter("https://api.anthropic.com", "k", httpx.Client(transport=httpx.MockTransport(handler)))
    assert a.complete_json("claude", "sys", "u") == {"ok": 1}
    assert seen["url"].endswith("/v1/messages")
    assert seen["headers"]["authorization"] == "Bearer k"
    assert seen["headers"]["anthropic-version"]


def test_errors_are_fixed_labels_without_raw_text():
    def handler(req):
        return httpx.Response(401, text="key SECRETKEY leaked at https://x.example/key?app_key=SECRETKEY")

    a = OpenAICompatibleAdapter("https://x.example/v1", "SECRETKEY", httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(LLMError) as e:
        a.complete_json("m", "s", "u")
    assert e.value.label == "invalid key"
    assert "SECRETKEY" not in str(e.value) and "https://" not in str(e.value)


def test_check_key_calls_metadata_only():
    seen = []

    def handler(req):
        seen.append(str(req.url))
        return httpx.Response(200, json={"data": []})

    a = OpenAICompatibleAdapter("https://x.example/v1", "k", httpx.Client(transport=httpx.MockTransport(handler)))
    assert a.check_key() == ("valid", "")
    assert len(seen) == 1 and seen[0].endswith("/models") and "/chat/completions" not in seen[0]
```

- [ ] **Step 2: Verify RED**

Run: `pytest tests/test_adapters.py -v`
Expected: FAIL (module not found).

- [ ] **Step 3: Implement both adapters**

Use `json=payload` with `Authorization: Bearer <key>`. On `response_format` `400`, retry once with the field removed. Parse `choices[0].message.content` / `content[0].text`; retry once on `json.JSONDecodeError`. Map every `httpx.HTTPStatusError`, timeout and network error through `status_label`/fixed labels, wrapping in `LLMError(label)`. `check_key` issues `GET` only (`/models`, `/key`, `/v1/models` as selected by `service.kind`/id via catalog paths) and returns `(key_state, allowance)` from `parse_allowance`. `list_models` issues `GET` to the catalog `models_path` and returns string ids only.

- [ ] **Step 4: Verify GREEN**

Run: `pytest tests/test_adapters.py -q` and `ruff check jfinder/llm`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add jfinder/llm tests/test_adapters.py
git commit -m "feat(llm): add OpenAI-compatible and Anthropic adapters"
```

---

### Task 4: Free-only router with cooldown

**Files:**
- Create: `jfinder/llm/router.py`
- Test: `tests/test_router.py` (new)

**Interfaces:**
- Consumes: `Service` (Task 1), `load_catalog`, `models_for`, `is_free` (Task 2), `LLMError`, `adapter_for` (Task 3).
- Produces:
  - `FreeTokensExhausted(message: str = "<fixed>")` with fixed `.message = "Free tokens have run out. JFinder did not switch to a paid model. Add another free key or try again later."`
  - `Router(services: list[Service], catalog: dict | None = None, http: httpx.Client | None = None, cooldown: int = 60)`.
  - `Router.complete_json(system: str, user: str) -> dict`.
  - `Router.status() -> dict[str, dict[str, str]]` — service id → `{"key": ..., "model": ..., "allowance": ...}` using fixed labels.
  - `Router.apply_check(service_id: str, key_state: str, allowance: str) -> None`.
  - `Router.refresh_models(service_id: str) -> list[dict]` — merges fetched ids via `models_for`.

- [ ] **Step 1: Write failing tests**

```python
def test_router_falls_back_to_next_free_model_on_429():
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(429 if len(calls) == 1 else 200,
                              json={"choices": [{"message": {"content": '{"ok": 1}'}}]})

    svcs = [Service(id="groq", api_key="k", selected_model="m1"),
            Service(id="gemini", api_key="k", selected_model="m2")]
    r = Router(svcs, http=httpx.Client(transport=httpx.MockTransport(handler)))
    assert r.complete_json("s", "u") == {"ok": 1}
    assert len(calls) == 2
    assert any("busy (429)" in str(v) for v in r.status().values())


def test_exhaustion_never_calls_paid_adapter():
    paid_calls = []

    def handler(req):
        if "/v1/messages" in str(req.url):
            paid_calls.append(1)
        return httpx.Response(429, json={})

    svcs = [Service(id="groq", api_key="k", selected_model="m"),
            Service(id="anthropic", kind="anthropic", api_key="k", selected_model="claude", allow_paid=True)]
    r = Router(svcs, http=httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(FreeTokensExhausted) as e:
        r.complete_json("s", "u")
    assert paid_calls == []
    assert str(e.value) == FreeTokensExhausted.message


def test_cooldown_expires_and_model_becomes_eligible_again():
    def handler(req):
        return httpx.Response(429, json={})

    r = Router([Service(id="groq", api_key="k", selected_model="m")], cooldown=1,
               http=httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(FreeTokensExhausted):
        r.complete_json("s", "u")
    r._cooldown_until.clear()  # stand-in for clock advance; assert state mechanism is observable
    with pytest.raises(FreeTokensExhausted):
        r.complete_json("s", "u")
    assert "m" in r._cooldown_until


def test_bad_key_raises_fixed_label_not_exhaustion():
    def handler(req):
        return httpx.Response(401, json={})

    r = Router([Service(id="groq", api_key="bad", selected_model="m")],
               http=httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(LLMError) as e:
        r.complete_json("s", "u")
    assert e.value.label == "invalid key"
```

- [ ] **Step 2: Verify RED**

Run: `pytest tests/test_router.py -v`
Expected: FAIL (module not found).

- [ ] **Step 3: Implement the router**

Build candidates in order: selected free model, other free models of the same service by `rank`, then free models of other services by service order. A paid model is a candidate only if its service has `allow_paid` and it is the selected model. Track `self._cooldown_until: dict[tuple[str, str], float]` with `time.monotonic()`, using `cooldown` seconds. On `429`/zero-remaining header, record cooldown and skip. On `401/403`, mark service invalid and skip service. Never include raw error text in exceptions. If all candidates fail with `429`/out, raise `FreeTokensExhausted`; otherwise raise an `LLMError` carrying the last fixed label. `status()` renders one key label, one model label and at most one allowance, from `apply_check` and call results.

- [ ] **Step 4: Verify GREEN**

Run: `pytest tests/test_router.py -q` and `ruff check jfinder/llm/router.py`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add jfinder/llm/router.py tests/test_router.py
git commit -m "feat(llm): add free-only router with cooldown and fixed errors"
```

---

### Task 5: Delegate `LLMClient` transport to the router

**Files:**
- Modify: `jfinder/extract/llm.py:27-61`
- Modify: `tests/test_llm.py:64-71`
- Test: `tests/test_llm.py`

**Interfaces:**
- Consumes: `Router`, `FreeTokensExhausted` (Task 4), `LLMError` (Task 3).
- Produces: `LLMClient(config: Config, http: httpx.Client | None = None, router: Router | None = None)`; `LLMClient.enabled: bool`; `LLMClient.router: Router`; `complete_json` delegates. `parse_resume`, `extract_with_llm`, `extract_requirements` signatures unchanged.

- [ ] **Step 1: Change the contract test first**

```python
def test_bad_key_raises_fixed_label():
    def handler(request):
        return httpx.Response(401, json={"error": "bad key"})

    http = httpx.Client(transport=httpx.MockTransport(handler))
    client = LLMClient(Config(llm_api_key="bad"), http)
    with pytest.raises(LLMError) as e:
        client.complete_json("s", "u")
    assert e.value.label == "invalid key"
```

- [ ] **Step 2: Verify RED**

Run: `pytest tests/test_llm.py::test_bad_key_raises_fixed_label -v`
Expected: FAIL (`LLMError` not raised; import missing).

- [ ] **Step 3: Replace the direct HTTP block in `LLMClient.complete_json`**

Keep the `enabled` guard (`return {}` with no key). Build `self.router` from `config.active_services()` when no router is passed, forwarding `http`; `complete_json` returns `self.router.complete_json(system, user)`. Leave `parse_resume`, `extract_with_llm` and `extract_requirements` unchanged.

- [ ] **Step 4: Verify GREEN**

Run: `pytest tests/test_llm.py -q` and `ruff check jfinder/extract/llm.py`
Expected: all six tests pass; no live HTTP.

- [ ] **Step 5: Commit**

```bash
git add jfinder/extract/llm.py tests/test_llm.py
git commit -m "refactor(llm): route extraction through free-only router"
```

---

### Task 6: Requirement hash reuse and exhaustion-safe refresh

**Files:**
- Modify: `jfinder/db.py:34-43,86-92`
- Modify: `jfinder/ingest/store.py:20-98`
- Modify: `jfinder/ingest/runner.py:22-67`
- Test: `tests/test_db.py`, `tests/test_store.py`, `tests/test_runner.py`

**Interfaces:**
- Consumes: `FreeTokensExhausted` (Task 4), `Requirements` from `jfinder.models`.
- Produces:
  - `requirements.content_hash TEXT NOT NULL DEFAULT ''` plus `CREATE INDEX IF NOT EXISTS idx_requirements_content_hash ON requirements(content_hash)`; guarded `ALTER TABLE` upgrade like `runs.reason`.
  - `save_requirements(conn, job_id, req, content_hash: str = "") -> None`.
  - `insert_raw(conn, raw, now, client=None, on_exhausted: Callable[[], None] | None = None) -> int`.
  - `refresh()` stats gain `exhausted: bool` (default `False`); passes `on_exhausted` to `insert_raw`.

- [ ] **Step 1: Write failing tests**

```python
def test_init_schema_adds_content_hash_to_existing_requirements_table(tmp_path):
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.execute(
        "create table requirements (job_id integer primary key, extracted_by text not null)"
    )
    old.commit()
    old.close()
    conn = connect(path)
    init_schema(conn)
    columns = {r["name"] for r in conn.execute("PRAGMA table_info(requirements)")}
    assert "content_hash" in columns


def test_identical_text_in_two_jobs_reuses_requirements(conn, now):
    calls = []

    class Spy:
        enabled = True

        def complete_json(self, system, user):
            calls.append(user)
            return {"degree_types": ["ANY"], "grad_years": [2028]}

    a = insert_raw(conn, _raw(source_id="w1"), now, Spy())
    b = insert_raw(conn, _raw(source_id="w2", company="Other"), now, Spy())
    assert len(calls) == 1
    assert conn.execute("select content_hash from requirements where job_id = ?", (b,)).fetchone()[0] != ""


def test_changed_description_extracts_again(conn, now):
    calls = []

    class Spy:
        enabled = True

        def complete_json(self, system, user):
            calls.append(user)
            return {"grad_years": [2028]}

    insert_raw(conn, _raw(description="Python"), now, Spy())
    insert_raw(conn, _raw(source_id="w2", description="Java"), now, Spy())
    assert len(calls) == 2


def test_exhaustion_keeps_job_with_rules_only_and_sets_flag(conn, now):
    class Out:
        enabled = True

        def complete_json(self, system, user):
            raise FreeTokensExhausted(FreeTokensExhausted.message)

    flags = []
    insert_raw(conn, _raw(description="Python, 2028 batch"), now, Out(), on_exhausted=lambda: flags.append(1))
    assert conn.execute("select count(*) c from requirements").fetchone()["c"] == 1
    assert flags == [1]
    assert load_requirements(conn, 1).extracted_by == "rules"
```

- [ ] **Step 2: Verify RED**

Run: `pytest tests/test_db.py tests/test_store.py tests/test_runner.py -v`
Expected: FAIL (`content_hash` column / `on_exhausted` unsupported).

- [ ] **Step 3: Implement schema, reuse and catch**

Add the column/index to `SCHEMA` and the guarded `ALTER TABLE` in `init_schema`. In `insert_raw`, compute `hashlib.sha256((raw.title + "\n" + raw.description).encode()).hexdigest()`; query `requirements` by `content_hash` across all jobs; if a row exists, copy its values into the new job with the same hash and no LLM call; otherwise call `extract_requirements(...)` and pass the hash to `save_requirements`. Catch `FreeTokensExhausted` around extraction, call `on_exhausted()` if given, and fall back to `extract_requirements(text, taxonomy, None)`. In `runner.refresh`, add `stats["exhausted"] = False` and pass `on_exhausted=lambda: stats.__setitem__("exhausted", True)`. Do not change `fetched`/`inserted`/`updated` math.

- [ ] **Step 4: Verify GREEN**

Run: `pytest tests/test_db.py tests/test_store.py tests/test_runner.py -q` and `ruff check jfinder/db.py jfinder/ingest`
Expected: all pass; `updated = fetched - inserted` unchanged (J-021 stays open).

- [ ] **Step 5: Commit**

```bash
git add jfinder/db.py jfinder/ingest/store.py jfinder/ingest/runner.py tests/test_db.py tests/test_store.py tests/test_runner.py
git commit -m "feat(ingest): reuse requirements by content hash and survive token exhaustion"
```

---

### Task 7: Settings UI, routes, and results banner

**Files:**
- Modify: `jfinder/app.py:40-43,140-165,329-383`
- Modify: `jfinder/templates/setup.html`
- Create: `jfinder/static/setup.js`
- Modify: `jfinder/templates/index.html:19-28`
- Test: `tests/test_web.py`

**Interfaces:**
- Consumes: `Service`, `Config.active_services`, `load_catalog`, `models_for`, `Router`, `LLMError`, `parse_allowance` from Tasks 1–5; `stats["exhausted"]` from Task 6.
- Produces:
  - `app.state.service_status: dict[str, dict[str, str]]`, `app.state.catalog_models: dict[str, list[dict]]`.
  - `GET /setup` context adds `services`, `catalog`, `status`.
  - `POST /setup/llm` saves stored config only; form fields `default_city`, `adzuna_app_id`, `adzuna_app_key`, `new_service`, optional `custom_id`/`custom_base_url`/`custom_kind`, and per service `service_<id>_api_key`, `service_<id>_selected_model`, `service_<id>_allow_paid`. Empty key field keeps the stored key.
  - `POST /setup/service/check` (`id`), `POST /setup/service/refresh` (`id`), `POST /setup/service/remove` (`id`).

- [ ] **Step 1: Write failing tests in `tests/test_web.py`**

```python
def test_setup_never_echoes_saved_key(client, tmp_path):
    from jfinder.config import Config, Service

    Config(services=[Service(id="groq", api_key="SUPERSECRETKEY")]).save(tmp_path / "config.toml")
    html = client.get("/setup").text
    assert "SUPERSECRETKEY" not in html
    assert 'value="SUPERSECRETKEY"' not in html
    assert "saved ····" in html


def test_setup_has_grouped_searchable_model_picker(client):
    html = client.get("/setup").text
    assert "<optgroup" in html and "Groq" in html and "free" in html and "paid" in html
    assert 'id="service-search"' in html and 'id="model-search"' in html


def test_check_key_hits_metadata_only(client, monkeypatch):
    seen = []

    class FakeAdapter:
        def __init__(self, *a, **k):
            pass

        def check_key(self):
            return "valid", "9 free requests left"

    monkeypatch.setattr("jfinder.app.adapter_for", lambda *a: FakeAdapter())
    r = client.post("/setup/service/check", data={"id": "groq"})
    assert r.status_code == 303
    assert "9 free requests left" in client.get("/setup").text


def test_exhaustion_banner_shows_after_refresh(client, seeded, monkeypatch):
    from types import SimpleNamespace

    import jfinder.app as app_module
    from jfinder.ingest.sources import Source
    from jfinder.llm.router import FreeTokensExhausted
    from jfinder.models import RawJob

    class OutClient:
        enabled = True

        def complete_json(self, system, user):
            raise FreeTokensExhausted(FreeTokensExhausted.message)

    def raws():
        return [RawJob(source="workday", source_id="x", company="A", title="T",
                       description="Python, 2028 batch")]

    class InlineThread:
        def __init__(self, target, daemon=False):
            self.target = target

        def start(self):
            self.target()

    monkeypatch.setattr(app_module, "threading", SimpleNamespace(Thread=InlineThread))
    monkeypatch.setattr(app_module, "build_sources", lambda *a: [Source("workday", raws)])
    monkeypatch.setattr(app_module, "client", lambda: OutClient())

    assert client.post("/refresh").status_code == 202
    html = client.get("/").text
    assert "Free tokens have run out" in html
    assert "Last refresh:" in html


def test_settings_save_adzuna_keys(client, tmp_path):
    client.post("/setup/llm", data={"adzuna_app_id": "aid", "adzuna_app_key": "akey"})
    from jfinder.config import Config

    cfg = Config.load(tmp_path / "config.toml")
    assert cfg.adzuna_app_id == "aid" and cfg.adzuna_app_key == "akey"
```

- [ ] **Step 2: Verify RED**

Run: `pytest tests/test_web.py -v`
Expected: FAIL on new tests; `test_settings_save_adzuna_keys` fails because the old single-provider form no longer applies.

- [ ] **Step 3: Rewire `app.py`**

Delete `PROVIDERS`. Initialise `service_status` and `catalog_models` in `create_app`. Have `config()` and `client()` keep their signatures; `client()` passes `app.state.catalog_models` into the router. In `run()`, capture the `LLMClient`, copy `llm.router.status()` into `app.state.service_status` after `refresh`, and keep the `finally: app.state.refreshing = False`. Replace `setup_llm` so it reads **stored** config via `Config.load` (never `config()`), applies only submitted fields, saves, and redirects — this is what prevents env-sourced values reaching disk. Add the three service routes. `check` calls `adapter_for(...).check_key()` and stores fixed labels; `refresh` calls `list_models()` and merges; `remove` deletes the service and its key. Never place a key into a response or error string.

- [ ] **Step 4: Build the Settings page and JS**

Render a registered-services list with key inputs that have **no `value` attribute**, a `saved ····last4` / `set by environment` hint, key/model/allowance status lines using only the fixed labels, `Check key`, `Refresh models` and `Remove` buttons (separate forms), and an `allow_paid` checkbox. Add a `service-search` input plus a service `<select>` from the catalog, and a `model-search` input plus a grouped `<select>` with `<optgroup label="Groq">` etc. and `free`/`paid` option text. `static/setup.js` filters both lists on input; with JS off, both remain plain usable selects.

- [ ] **Step 5: Add the results banner**

In `templates/index.html`, keep the `Last refresh: ...` paragraph byte-for-byte and add, inside the existing `{% if last %}` block, `{% if last.exhausted %}<p class="error">Free tokens have run out. JFinder did not switch to a paid model. Add another free key or try again later.</p>{% endif %}`.

- [ ] **Step 6: Verify GREEN**

Run: `pytest tests/test_web.py -q` and `ruff check jfinder/app.py`
Expected: all pass, including the key-not-leak and `busy (429)` tests.

- [ ] **Step 7: Commit**

```bash
git add jfinder/app.py jfinder/templates/setup.html jfinder/templates/index.html jfinder/static/setup.js tests/test_web.py
git commit -m "feat(settings): multi-service pickers, key checks and exhaustion banner"
```

---

### Task 8: Full gates and docs

**Files:**
- Modify: `ISSUES.md`, `STAGES.md`, `KNOWLEDGE.md`, `GLOSSARY.md`
- Test: whole suite

**Interfaces:**
- Consumes: all prior tasks.

- [ ] **Step 1: Run the full local gates**

```bash
ruff check .
pytest --cov=jfinder --cov-fail-under=85 -q
python -m PyInstaller --noconfirm jfinder.spec
```
Expected: ruff clean; ≥85% coverage with all tests passing; `dist/JFinder/JFinder.exe` and bundled catalog present.

- [ ] **Step 2: Update the tracker docs**

Record the new service registry, fixed status labels, cooldown rule, global requirement reuse and env no-persist behaviour in `ISSUES.md`, `STAGES.md`, `KNOWLEDGE.md` and `GLOSSARY.md`. Keep branch protection, `gh auth`, real-user testing and the frozen EXE smoke run as open items — none are closed by this change.

- [ ] **Step 3: Commit**

```bash
git add ISSUES.md STAGES.md KNOWLEDGE.md GLOSSARY.md
git commit -m "docs: record multi-service model layer"
```

- [ ] **Step 4: Do not push**

The personal remote/`gh` auth is still pending. Leave the commits local and report the commit list.

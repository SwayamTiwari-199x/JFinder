import httpx
import pytest

from jfinder.llm.adapters import LLMError
from jfinder.llm.router import FreeTokensExhausted, Router
from jfinder.models import Service

FREE_GROQ = "openai/gpt-oss-20b"
FREE_GEMINI = "gemini-2.0-flash"


def _response(payload: dict, status: int = 200, headers: dict | None = None) -> httpx.Response:
    return httpx.Response(status, json=payload, headers=headers or {})


def _json_response() -> httpx.Response:
    return _response({"choices": [{"message": {"content": '{"ok": 1}'}}]})


def test_router_falls_back_to_next_free_model_on_429():
    calls = []

    def handler(req):
        calls.append(1)
        return _response({}, 429) if len(calls) == 1 else _json_response()

    svcs = [
        Service(id="groq", api_key="k", selected_model=FREE_GROQ),
        Service(id="gemini", api_key="k", selected_model=FREE_GEMINI),
    ]
    r = Router(svcs, http=httpx.Client(transport=httpx.MockTransport(handler)))
    assert r.complete_json("s", "u") == {"ok": 1}
    assert len(calls) == 2
    assert any("busy (429)" in str(v) for v in r.status().values())


def test_exhaustion_never_calls_paid_adapter():
    paid_calls = []

    def handler(req):
        if "/v1/messages" in str(req.url):
            paid_calls.append(1)
        return _response({}, 429)

    svcs = [
        Service(id="groq", api_key="k", selected_model=FREE_GROQ),
        Service(
            id="anthropic",
            kind="anthropic",
            api_key="k",
            selected_model="claude-sonnet-4-5",
            allow_paid=True,
        ),
    ]
    r = Router(svcs, http=httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(FreeTokensExhausted) as e:
        r.complete_json("s", "u")
    assert paid_calls == []
    assert str(e.value) == FreeTokensExhausted.message


def test_cooldown_expires_and_model_becomes_eligible_again(monkeypatch):
    import jfinder.llm.router as router_module

    clock = [0.0]
    monkeypatch.setattr(router_module.time, "monotonic", lambda: clock[0])
    calls = []

    def handler(req):
        calls.append(1)
        return _response({}, 429)

    r = Router(
        [Service(id="groq", api_key="k", selected_model=FREE_GROQ)],
        cooldown=60,
        http=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(FreeTokensExhausted):
        r.complete_json("s", "u")
    assert calls == [1]
    assert ("groq", FREE_GROQ) in r._cooldown_until

    clock[0] = 61.0
    with pytest.raises(FreeTokensExhausted):
        r.complete_json("s", "u")
    assert calls == [1, 1]
    assert ("groq", FREE_GROQ) in r._cooldown_until
    assert r._cooldown_until[("groq", FREE_GROQ)] == 121.0


def test_bad_key_raises_fixed_label_not_exhaustion():
    def handler(req):
        return _response({}, 401)

    r = Router(
        [Service(id="groq", api_key="bad", selected_model=FREE_GROQ)],
        http=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(LLMError) as e:
        r.complete_json("s", "u")
    assert e.value.label == "invalid key"


def test_zero_remaining_marks_tokens_out_for_next_call():
    calls = []

    def handler(req):
        calls.append(1)
        return _response(
            {"choices": [{"message": {"content": '{"ok": 1}'}}]},
            200,
            {"x-ratelimit-remaining-tokens": "0"},
        )

    r = Router(
        [Service(id="groq", api_key="k", selected_model=FREE_GROQ)],
        http=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    assert r.complete_json("s", "u") == {"ok": 1}
    with pytest.raises(FreeTokensExhausted):
        r.complete_json("s", "u")
    assert calls == [1]
    assert "tokens out" in str(r.status())


def test_refreshed_free_model_can_be_used():
    model = "meta-llama/llama-3.3-70b-instruct:free"
    seen = []

    def handler(req):
        seen.append(str(req.url))
        return _json_response()

    r = Router(
        [Service(id="openrouter", api_key="k", selected_model=model)],
        extra_models={"openrouter": [model]},
        http=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    assert r.complete_json("s", "u") == {"ok": 1}
    assert len(seen) == 1


def test_invalid_key_skips_other_models_on_the_same_service():
    calls = []

    def handler(req):
        calls.append(1)
        return _response({}, 401)

    r = Router(
        [
            Service(
                id="openrouter",
                api_key="bad",
                selected_model="one:free",
            )
        ],
        extra_models={"openrouter": ["two:free"]},
        http=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(LLMError) as e:
        r.complete_json("s", "u")
    assert e.value.label == "invalid key"
    assert len(calls) == 1


def test_apply_check_updates_fixed_status_labels():
    r = Router([Service(id="groq", api_key="k", selected_model=FREE_GROQ)])
    r.apply_check("groq", "invalid key", "")
    assert r.status()["groq"]["key"] == "invalid key"

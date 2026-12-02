import json

import httpx
import pytest

from jfinder.llm.adapters import (
    AnthropicAdapter,
    LLMError,
    OpenAICompatibleAdapter,
    adapter_for,
)
from jfinder.models import Service


def test_openai_adapter_sends_json_payload_and_parses_content():
    seen = {}

    def handler(req):
        seen["url"] = str(req.url)
        seen["auth"] = req.headers.get("authorization")
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"ok": true}'}}]})

    a = OpenAICompatibleAdapter(
        "https://x.example/v1", "k", httpx.Client(transport=httpx.MockTransport(handler))
    )
    assert a.complete_json("m", "sys", "user") == {"ok": True}
    assert seen["url"].endswith("/chat/completions") and seen["auth"] == "Bearer k"
    assert seen["body"]["model"] == "m" and seen["body"]["temperature"] == 0
    assert seen["body"]["response_format"] == {"type": "json_object"}
    assert seen["body"]["messages"][0] == {"role": "system", "content": "sys"}


def test_openai_adapter_retries_without_response_format_on_400():
    calls = []

    def handler(req):
        body = json.loads(req.content)
        calls.append("response_format" in body)
        return httpx.Response(
            200 if len(calls) == 2 else 400,
            json={"choices": [{"message": {"content": '{"ok": 1}'}}]},
        )

    a = OpenAICompatibleAdapter(
        "https://x.example/v1", "k", httpx.Client(transport=httpx.MockTransport(handler))
    )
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

    a = AnthropicAdapter(
        "https://api.anthropic.com", "k", httpx.Client(transport=httpx.MockTransport(handler))
    )
    assert a.complete_json("claude", "sys", "u") == {"ok": 1}
    assert seen["url"].endswith("/v1/messages")
    assert seen["headers"]["authorization"] == "Bearer k"
    assert seen["headers"]["anthropic-version"]


def test_errors_are_fixed_labels_without_raw_text():
    def handler(req):
        return httpx.Response(401, text="key SECRETKEY leaked at https://x.example/key?app_key=SECRETKEY")

    a = OpenAICompatibleAdapter(
        "https://x.example/v1",
        "SECRETKEY",
        httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(LLMError) as e:
        a.complete_json("m", "s", "u")
    assert e.value.label == "invalid key"
    assert "SECRETKEY" not in str(e.value) and "https://" not in str(e.value)


def test_check_key_calls_metadata_only():
    seen = []

    def handler(req):
        seen.append(str(req.url))
        return httpx.Response(200, json={"data": []})

    a = OpenAICompatibleAdapter(
        "https://x.example/v1", "k", httpx.Client(transport=httpx.MockTransport(handler))
    )
    assert a.check_key() == ("valid", "")
    assert len(seen) == 1 and seen[0].endswith("/models") and "/chat/completions" not in seen[0]


def test_check_key_uses_catalog_path_and_allowance():
    seen = []

    def handler(req):
        seen.append(str(req.url))
        return httpx.Response(
            200,
            json={"data": {"free_model_daily_requests": {"remaining": 41}, "limit_remaining": 9}},
        )

    a = OpenAICompatibleAdapter(
        "https://openrouter.ai/api/v1",
        "k",
        httpx.Client(transport=httpx.MockTransport(handler)),
        service_id="openrouter",
    )
    assert a.check_key() == ("valid", "41 free requests left")
    assert seen == ["https://openrouter.ai/api/v1/key"]


def test_list_models_returns_ids_only():
    def handler(req):
        return httpx.Response(200, json={"data": [{"id": "new-1"}, {"id": "new-2"}]})

    a = OpenAICompatibleAdapter(
        "https://x.example/v1", "k", httpx.Client(transport=httpx.MockTransport(handler))
    )
    assert a.list_models() == ["new-1", "new-2"]


def test_custom_service_without_metadata_endpoint_is_not_checked():
    def handler(req):
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        known = OpenAICompatibleAdapter("https://x.example/v1", "k", http, service_id="groq")
        custom = adapter_for(
            Service(id="ollama", kind="openai", base_url="https://x.example/v1", api_key="k"),
            http,
        )
        assert known.check_key()[0] == "http error (404)"
        assert custom.check_key()[0] == "not checked"


def test_invalid_base_url_returns_fixed_network_error():
    with httpx.Client() as http:
        a = OpenAICompatibleAdapter("http://[::1", "k", http)
        assert a.check_key() == ("network error", "")
        assert a.list_models() == []
        with pytest.raises(LLMError) as e:
            a.complete_json("m", "s", "u")
        assert e.value.label == "network error"
        assert "http://" not in str(e.value)


def test_adapter_for_dispatches_on_service_kind():
    http = httpx.Client()
    assert isinstance(adapter_for(Service(id="groq", api_key="k"), http), OpenAICompatibleAdapter)
    assert isinstance(
        adapter_for(Service(id="anthropic", kind="anthropic", api_key="k"), http), AnthropicAdapter
    )

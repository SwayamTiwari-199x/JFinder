from pathlib import Path

from jfinder.model_catalog import is_free, load_catalog, models_for, parse_allowance, status_label


def test_catalog_seeds_only_free_ids():
    cat = load_catalog()
    assert set(cat) >= {"groq", "gemini", "openrouter", "anthropic", "custom"}
    assert is_free("groq", "openai/gpt-oss-20b") is True
    assert is_free("gemini", "gemini-2.0-flash") is True
    assert is_free("openrouter", "meta-llama/llama-3:free") is True
    assert is_free("openrouter", "meta-llama/llama-3") is False
    assert is_free("anthropic", "claude-sonnet-4-5") is False
    assert is_free("custom", "anything") is False


def test_merged_models_are_paid_unless_locally_free():
    rows = models_for("groq", ["openai/gpt-oss-20b", "new-model", "new-model"])
    flags = {r["id"]: r["free"] for r in rows}
    assert flags == {"openai/gpt-oss-20b": True, "new-model": False}


def test_status_labels_are_fixed():
    assert status_label(200, "openai") == "valid"
    assert status_label(401, "openai") == "invalid key"
    assert status_label(403, "openai") == "invalid key"
    assert status_label(429, "openai") == "busy (429)"
    assert status_label(404, "model") == "model unavailable"
    assert status_label(503, "model") == "server error (503)"
    assert status_label(404, "custom") == "not checked"
    assert status_label(400, "openai") == "http error (400)"


def test_allowance_never_mixes_credits_with_tokens():
    headers = {"x-ratelimit-remaining-tokens": "17998"}
    assert parse_allowance("groq", headers) == "17998 tokens left"
    body = {"data": {"free_model_daily_requests": {"remaining": 41}, "limit_remaining": 9}}
    assert parse_allowance("openrouter", {}, body) == "41 free requests left"
    assert "9 tokens" not in parse_allowance("openrouter", {}, body)
    assert parse_allowance("anthropic", {"anthropic-ratelimit-tokens-remaining": "7"}) == (
        "7 tokens left"
    )
    assert parse_allowance("gemini", {}) == ""


def test_spec_bundles_catalog():
    spec = Path("jfinder.spec").read_text(encoding="utf-8")
    assert '("jfinder/model_catalog.toml", "jfinder")' in spec

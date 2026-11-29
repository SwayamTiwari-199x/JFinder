import json

import httpx
import pytest

from jfinder.config import Config
from jfinder.extract.llm import LLMClient, extract_requirements, extract_with_llm, parse_resume
from jfinder.llm.adapters import LLMError
from jfinder.models import Service

RESUME_JSON = {
    "name": "Swayam",
    "degree": "BVOC",
    "specialisation": "AIDS",
    "year_of_study": 2,
    "graduation_year": 2028,
    "city": "Mumbai",
    "skills": ["python"],
}


def _client(payload: dict, status: int = 200) -> LLMClient:
    def handler(request: httpx.Request) -> httpx.Response:
        body = {
            "choices": [{"message": {"content": json.dumps(payload)}}],
        }
        return httpx.Response(status, json=body)

    cfg = Config(llm_api_key="test-key")
    return LLMClient(cfg, httpx.Client(transport=httpx.MockTransport(handler)))


def test_resume_parse_returns_profile_fields():
    out = parse_resume("Swayam, BVoc AIDS, 2nd year, 2028, Mumbai, Python", _client(RESUME_JSON))
    assert out["graduation_year"] == 2028
    assert out["degree"] == "BVOC"


def test_resume_parse_discards_unknown_degree():
    out = parse_resume("text", _client({**RESUME_JSON, "degree": "BACHELOR_OF_VIBES"}))
    assert out["degree"] is None


def test_no_key_returns_none():
    assert extract_with_llm("text", LLMClient(Config())) is None


def test_llm_fills_only_what_rules_missed():
    req = extract_requirements(
        "Marketing intern. Open to any graduate.",
        {},
        _client(
            {"degree_types": ["BSC"], "grad_years": [2028], "exp_years": None, "remote": False}
        ),
    )
    assert req.degree_types == {"ANY"}  # rules saw "any graduate"; LLM's BSC is ignored
    assert req.grad_years == {2028}  # rules found nothing; LLM filled it
    assert req.extracted_by == "rules+llm"


def test_rules_alone_when_requirements_known():
    req = extract_requirements("B.Tech, 2027 batch", {}, _client({"grad_years": [2028]}))
    assert req.grad_years == {2027} and req.extracted_by == "rules"


def test_bad_key_raises_fixed_label():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "bad key"})

    http = httpx.Client(transport=httpx.MockTransport(handler))
    client = LLMClient(Config(llm_api_key="bad"), http)
    with pytest.raises(LLMError) as e:
        client.complete_json("s", "u")
    assert e.value.label == "invalid key"


def test_service_only_key_enables_client():
    assert LLMClient(Config(services=[Service(id="groq", api_key="k")])).enabled

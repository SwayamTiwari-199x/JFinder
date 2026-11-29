import httpx
import pytest

from jfinder.config import Config
from jfinder.ingest.sources import build_sources, failure_reason


def _status_error(status: int, secret: str = "SECRETKEY") -> httpx.HTTPStatusError:
    request = httpx.Request("GET", f"https://api.adzuna.com/v1/search/1?app_key={secret}")
    return httpx.HTTPStatusError(
        f"Client error {status} for url {request.url} with app_key={secret}",
        request=request,
        response=httpx.Response(status, request=request),
    )


def test_failure_reason_for_busy_source_does_not_expose_the_key():
    reason = failure_reason(_status_error(429))
    assert reason == "busy (429)"
    assert "SECRETKEY" not in reason


@pytest.mark.parametrize(
    ("exc", "expected"),
    [
        (_status_error(404), "not found (404)"),
        (_status_error(500), "server error (500)"),
        (httpx.TimeoutException("slow"), "timed out"),
        (httpx.ConnectError("offline"), "network error"),
        (ValueError("bad json"), "bad response"),
    ],
)
def test_failure_reason_uses_fixed_labels(exc, expected):
    assert failure_reason(exc) == expected


def test_build_sources_gives_each_board_an_explicit_name(tmp_path):
    companies = tmp_path / "companies.toml"
    companies.write_text('[[greenhouse]]\ntoken = "acme"\n', encoding="utf-8")
    with httpx.Client() as http:
        sources = build_sources(companies, Config(), http)
    assert [s.name for s in sources] == ["greenhouse:acme"]
    assert callable(sources[0].fetch)


def test_build_sources_registers_adzuna_only_with_both_keys(tmp_path):
    companies = tmp_path / "companies.toml"
    companies.write_text('[[greenhouse]]\ntoken = "acme"\n', encoding="utf-8")
    config = Config(adzuna_app_id="id", adzuna_app_key="key")
    with httpx.Client() as http:
        names = [s.name for s in build_sources(companies, config, http)]
    assert names == ["greenhouse:acme", "adzuna"]

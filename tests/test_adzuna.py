import httpx

from jfinder.ingest.adzuna import fetch_adzuna


def _payload(*results):
    return {"results": list(results)}


def _client(payload, seen=None) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return httpx.Response(200, json=payload)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_adzuna_parses_and_filters():
    payload = _payload(
        {
            "id": "1",
            "title": "Data Science Intern",
            "company": {"display_name": "Acme"},
            "location": {"display_name": "Mumbai, Maharashtra"},
            "description": "Python, 2028 batch",
            "redirect_url": "https://adzuna.example/1",
        },
        {
            "id": "2",
            "title": "Data Science Intern",
            "company": {"display_name": "Acme"},
            "location": {"display_name": "London, United Kingdom"},
            "description": "",
            "redirect_url": "https://adzuna.example/2",
        },
        {
            "id": "3",
            "title": "Staff Engineer",
            "company": {"display_name": "Acme"},
            "location": {"display_name": "Pune"},
            "description": "",
            "redirect_url": "https://adzuna.example/3",
        },
    )

    with _client(payload) as http:
        jobs = fetch_adzuna("id", "key", http)

    assert len(jobs) == 1
    assert jobs[0].source == "adzuna"
    assert jobs[0].company == "Acme"
    assert jobs[0].locations == ["Mumbai, Maharashtra"]
    assert jobs[0].apply_url == "https://adzuna.example/1"


def test_adzuna_sends_credentials_and_india_country():
    seen: list[httpx.Request] = []
    with _client(_payload(), seen) as http:
        fetch_adzuna("my-id", "my-key", http)

    url = str(seen[0].url)
    assert "/jobs/in/search/1" in url
    assert "app_id=my-id" in url and "app_key=my-key" in url and "what=intern" in url


def test_adzuna_stops_when_a_page_is_empty():
    calls: list[httpx.Request] = []
    with _client(_payload(), calls) as http:
        assert fetch_adzuna("id", "key", http, pages=3) == []
    assert len(calls) == 1

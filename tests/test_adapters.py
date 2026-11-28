import json

import httpx

from jfinder.ingest.greenhouse import fetch_greenhouse
from jfinder.ingest.lever import fetch_lever
from jfinder.ingest.workday import fetch_workday


def _posting(i: int, title: str = "Data Science Intern") -> dict:
    return {
        "title": title,
        "externalPath": f"/job/Mumbai/{title.replace(' ', '-')}_R-{i}",
        "locationsText": "Mumbai, India",
    }


def _workday_handler(total: int, limit: int):
    def handler(request: httpx.Request) -> httpx.Response:
        if "/jobs" in request.url.path and request.method == "POST":
            body = json.loads(request.content)
            offset = body["offset"]
            page = [_posting(i) for i in range(offset, min(offset + limit, total))]
            return httpx.Response(200, json={"total": total, "jobPostings": page})
        return httpx.Response(
            200, json={"jobPostingInfo": {"jobDescription": "<p>Python, 2028 batch</p>"}}
        )

    return handler


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_workday_parses_and_filters():
    with _client(_workday_handler(total=1, limit=20)) as http:
        jobs = fetch_workday("acme", "wd3", "Careers", http)
    assert len(jobs) == 1
    assert jobs[0].title == "Data Science Intern"
    assert jobs[0].source == "workday"
    assert jobs[0].description == "Python, 2028 batch"
    assert jobs[0].apply_url.startswith("https://acme.wd3.myworkdayjobs.com/Careers/job/")


def test_workday_paginates_until_total():
    with _client(_workday_handler(total=25, limit=20)) as http:
        jobs = fetch_workday("acme", "wd3", "Careers", http, max_details=0)
    assert len(jobs) == 25


def test_workday_stops_at_max_pages():
    # A tenant reporting thousands of postings must not be paged to exhaustion.
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls.append(body["offset"])
        offset = body["offset"]
        page = [_posting(i) for i in range(offset, offset + 20)]
        return httpx.Response(200, json={"total": 2000, "jobPostings": page})

    with _client(handler) as http:
        fetch_workday("acme", "wd3", "Careers", http, max_details=0, max_pages=3)
    assert calls == [0, 20, 40]


def test_workday_drops_non_india_and_non_intern():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "total": 2,
                "jobPostings": [
                    {
                        "title": "Data Science Intern",
                        "externalPath": "/a",
                        "locationsText": "London, UK",
                    },
                    {
                        "title": "Staff Engineer",
                        "externalPath": "/b",
                        "locationsText": "Pune, India",
                    },
                ],
            },
        )

    with _client(handler) as http:
        assert fetch_workday("acme", "wd3", "Careers", http) == []


def test_workday_empty_board():
    with _client(_workday_handler(total=0, limit=20)) as http:
        assert fetch_workday("acme", "wd3", "Careers", http) == []


def test_greenhouse_parses_and_prefers_employer_url():
    payload = {
        "jobs": [
            {
                "id": 1,
                "title": "Marketing Intern",
                "absolute_url": "https://boards.greenhouse.io/acme/jobs/1",
                "location": {"name": "Bengaluru, India"},
                "content": "&lt;p&gt;SEO and copywriting&lt;/p&gt;",
            },
            {
                "id": 2,
                "title": "Sales Intern",
                "absolute_url": "https://boards.greenhouse.io/acme/jobs/2",
                "location": {"name": "New York, USA"},
                "content": "",
            },
        ]
    }

    with _client(lambda r: httpx.Response(200, json=payload)) as http:
        jobs = fetch_greenhouse("acme", http)
    assert len(jobs) == 1
    assert jobs[0].apply_url == "https://boards.greenhouse.io/acme/jobs/1"
    assert jobs[0].locations == ["Bengaluru, India"]
    assert jobs[0].description == "SEO and copywriting"


def test_lever_parses():
    payload = [
        {
            "id": "abc",
            "text": "Graduate Engineer Trainee",
            "hostedUrl": "https://jobs.lever.co/acme/abc",
            "categories": {"location": "Pune"},
            "descriptionPlain": "C++ and embedded systems",
        },
        {
            "id": "def",
            "text": "Senior Engineer",
            "hostedUrl": "https://jobs.lever.co/acme/def",
            "categories": {"location": "Pune"},
            "descriptionPlain": "",
        },
    ]

    with _client(lambda r: httpx.Response(200, json=payload)) as http:
        jobs = fetch_lever("acme", http)
    assert len(jobs) == 1
    assert jobs[0].apply_url == "https://jobs.lever.co/acme/abc"
    assert jobs[0].source == "lever"

from __future__ import annotations

import httpx

from jfinder.ingest.base import strip_html
from jfinder.ingest.normalize import is_india, title_matches
from jfinder.models import RawJob


def fetch_greenhouse(token: str, http: httpx.Client, company: str | None = None) -> list[RawJob]:
    resp = http.get(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true")
    resp.raise_for_status()

    jobs: list[RawJob] = []
    for j in resp.json().get("jobs", []):
        location = (j.get("location") or {}).get("name", "") or ""
        locations = [location] if location else []
        if not is_india(locations) or not title_matches(j.get("title", "")):
            continue
        jobs.append(
            RawJob(
                source="greenhouse",
                source_id=str(j.get("id", "")),
                company=company or token,
                title=j.get("title", ""),
                locations=locations,
                remote="remote" in location.lower(),
                description=strip_html(j.get("content", "")),
                apply_url=j.get("absolute_url", ""),
            )
        )
    return jobs

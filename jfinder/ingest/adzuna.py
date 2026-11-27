from __future__ import annotations

import httpx

from jfinder.ingest.normalize import is_india, title_matches
from jfinder.models import RawJob


def fetch_adzuna(
    app_id: str,
    app_key: str,
    http: httpx.Client,
    what: str = "intern",
    pages: int = 1,
) -> list[RawJob]:
    jobs: list[RawJob] = []
    for page in range(1, pages + 1):
        resp = http.get(
            f"https://api.adzuna.com/v1/api/jobs/in/search/{page}",
            params={
                "app_id": app_id,
                "app_key": app_key,
                "what": what,
                "results_per_page": 50,
                "content-type": "application/json",
            },
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
        if not results:
            break

        for r in results:
            location = (r.get("location") or {}).get("display_name", "") or ""
            locations = [location] if location else []
            if not is_india(locations) or not title_matches(r.get("title", "")):
                continue
            jobs.append(
                RawJob(
                    source="adzuna",
                    source_id=str(r.get("id", "")),
                    company=(r.get("company") or {}).get("display_name", "") or "Unknown",
                    title=r.get("title", ""),
                    locations=locations,
                    remote="remote" in location.lower(),
                    description=r.get("description", "") or "",
                    apply_url=r.get("redirect_url", "") or "",
                )
            )
    return jobs

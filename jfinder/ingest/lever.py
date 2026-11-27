from __future__ import annotations

import httpx

from jfinder.ingest.normalize import is_india, title_matches
from jfinder.models import RawJob


def fetch_lever(company: str, http: httpx.Client, display_name: str | None = None) -> list[RawJob]:
    resp = http.get(f"https://api.lever.co/v0/postings/{company}?mode=json")
    resp.raise_for_status()

    jobs: list[RawJob] = []
    for j in resp.json():
        location = (j.get("categories") or {}).get("location", "") or ""
        locations = [location] if location else []
        if not is_india(locations) or not title_matches(j.get("text", "")):
            continue
        jobs.append(
            RawJob(
                source="lever",
                source_id=str(j.get("id", "")),
                company=display_name or company,
                title=j.get("text", ""),
                locations=locations,
                remote="remote" in location.lower(),
                description=j.get("descriptionPlain", "") or "",
                apply_url=j.get("hostedUrl", ""),
            )
        )
    return jobs

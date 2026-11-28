from __future__ import annotations

import re

import httpx

from jfinder.ingest.base import strip_html
from jfinder.ingest.normalize import is_india, title_matches
from jfinder.models import RawJob

_MULTI = re.compile(r"^\d+\s+locations?$", re.I)


def fetch_workday(
    tenant: str,
    wd: str,
    site: str,
    http: httpx.Client,
    company: str | None = None,
    search: str = "intern",
    limit: int = 20,
    max_details: int = 15,
    max_pages: int = 10,
) -> list[RawJob]:
    host = f"https://{tenant}.{wd}.myworkdayjobs.com"
    url = f"{host}/wday/cxs/{tenant}/{site}/jobs"
    company = company or tenant

    postings: list[dict] = []
    offset, total, pages = 0, None, 0
    # One page costs ~3.6s and Workday 429s on bursts, so a big tenant (Accenture
    # reports 2,000 intern postings) must not be paged to exhaustion.
    while (total is None or offset < total) and pages < max_pages:
        resp = http.post(
            url,
            json={"appliedFacets": {}, "limit": limit, "offset": offset, "searchText": search},
        )
        resp.raise_for_status()
        data = resp.json()
        total = data.get("total", 0)
        page = data.get("jobPostings", [])
        if not page:
            break
        postings.extend(page)
        offset += limit
        pages += 1

    jobs: list[RawJob] = []
    details_used = 0
    for p in postings:
        location = p.get("locationsText", "") or ""
        locations = [] if _MULTI.match(location) else [location]
        if not is_india(locations) or not title_matches(p.get("title", "")):
            continue

        path = p.get("externalPath", "")
        description = ""
        # The list endpoint carries no description; fetch the detail for the few that survive filtering.
        if path and details_used < max_details:
            details_used += 1
            detail = http.get(f"{host}/wday/cxs/{tenant}/{site}{path}")
            if detail.status_code == 200:
                description = strip_html(
                    detail.json().get("jobPostingInfo", {}).get("jobDescription", "")
                )

        jobs.append(
            RawJob(
                source="workday",
                source_id=path or p.get("title", ""),
                company=company,
                title=p.get("title", ""),
                locations=locations,
                remote="remote" in location.lower(),
                description=description,
                apply_url=f"{host}/{site}{path}" if path else url,
            )
        )
    return jobs

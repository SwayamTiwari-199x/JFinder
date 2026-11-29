from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import httpx

from jfinder.config import Config
from jfinder.ingest.adzuna import fetch_adzuna
from jfinder.ingest.greenhouse import fetch_greenhouse
from jfinder.ingest.lever import fetch_lever
from jfinder.ingest.workday import fetch_workday
from jfinder.models import RawJob


@dataclass(frozen=True)
class Source:
    """A named board and the fetch that reads it."""

    name: str
    fetch: Callable[[], list[RawJob]]


def failure_reason(exc: Exception) -> str:
    """A short, safe label for a failed source; never the exception text or URL."""
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        if status == 429:
            return "busy (429)"
        if status == 404:
            return "not found (404)"
        if status >= 500:
            return f"server error ({status})"
        return f"http error ({status})"
    if isinstance(exc, httpx.TimeoutException):
        return "timed out"
    if isinstance(exc, httpx.RequestError):
        return "network error"
    return "bad response"


def build_sources(companies_path: Path, config: Config, http: httpx.Client) -> list[Source]:
    if not companies_path.exists():
        return []
    data = tomllib.loads(companies_path.read_text(encoding="utf-8"))
    sources: list[Source] = []

    for entry in data.get("workday", []):
        sources.append(
            Source(
                f"workday:{entry['tenant']}",
                lambda e=entry: fetch_workday(e["tenant"], e["wd"], e["site"], http, e.get("name")),
            )
        )
    for entry in data.get("greenhouse", []):
        sources.append(
            Source(
                f"greenhouse:{entry['token']}",
                lambda e=entry: fetch_greenhouse(e["token"], http, e.get("name")),
            )
        )
    for entry in data.get("lever", []):
        sources.append(
            Source(
                f"lever:{entry['company']}",
                lambda e=entry: fetch_lever(e["company"], http, e.get("name")),
            )
        )
    if config.adzuna_app_id and config.adzuna_app_key:
        sources.append(
            Source(
                "adzuna",
                lambda: fetch_adzuna(config.adzuna_app_id, config.adzuna_app_key, http),
            )
        )
    return sources

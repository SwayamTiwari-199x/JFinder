from __future__ import annotations

import json

import httpx

from jfinder.config import Config
from jfinder.extract.rules import extract
from jfinder.models import Requirements

DEGREE_ENUM = {"ENGINEERING_UG", "BSC", "BVOC", "BCA", "MCA", "MTECH", "MSC", "ANY"}

_RESUME_SYSTEM = """You read an Indian student's resume and return JSON only.
Keys: name, degree, specialisation, year_of_study, graduation_year, city, skills.
degree must be one of: ENGINEERING_UG, BSC, BVOC, BCA, MCA, MTECH, MSC, ANY.
year_of_study is 1-4. graduation_year is a four-digit year. skills is a list of short
lowercase technology or domain names. Use null when the resume does not say."""

_EXTRACT_SYSTEM = """You read a job posting and return JSON only.
Keys: degree_types, grad_years, exp_years, remote.
degree_types is a list from: ENGINEERING_UG, BSC, BVOC, BCA, MCA, MTECH, MSC, ANY.
grad_years is a list of four-digit graduation years the posting accepts.
exp_years is the minimum years of experience required, or null.
remote is true or false. Never guess: use an empty list or null when the posting does not say."""


class LLMClient:
    def __init__(self, config: Config, http: httpx.Client | None = None):
        self.config = config
        self._http = http

    @property
    def enabled(self) -> bool:
        return bool(self.config.llm_api_key)

    def complete_json(self, system: str, user: str) -> dict:
        if not self.enabled:
            return {}
        payload = {
            "model": self.config.llm_model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user[:8000]},
            ],
        }
        headers = {"Authorization": f"Bearer {self.config.llm_api_key}"}
        url = f"{self.config.llm_base_url.rstrip('/')}/chat/completions"
        http = self._http or httpx.Client(timeout=60)

        last_error: Exception | None = None
        for _ in range(2):
            resp = http.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            try:
                return json.loads(content)
            except json.JSONDecodeError as exc:
                last_error = exc
        raise RuntimeError(f"the model did not return JSON: {last_error}")


def parse_resume(text: str, client: LLMClient) -> dict:
    data = client.complete_json(_RESUME_SYSTEM, text)
    for key in ("year_of_study", "graduation_year"):
        try:
            data[key] = int(data[key]) if data.get(key) is not None else None
        except (TypeError, ValueError):
            data[key] = None
    if data.get("degree") not in DEGREE_ENUM:
        data["degree"] = None
    return data


def extract_with_llm(text: str, client: LLMClient) -> Requirements | None:
    if not client.enabled or not text.strip():
        return None
    data = client.complete_json(_EXTRACT_SYSTEM, text)
    if not data:
        return None
    years = set()
    for y in data.get("grad_years") or []:
        try:
            years.add(int(y))
        except (TypeError, ValueError):
            continue
    return Requirements(
        degree_types={d for d in data.get("degree_types") or [] if d in DEGREE_ENUM},
        grad_years=years,
        exp_years=data.get("exp_years"),
        remote=data.get("remote"),
        extracted_by="llm",
    )


def extract_requirements(
    text: str, taxonomy: dict[str, list[str]], client: LLMClient | None = None
) -> Requirements:
    req = extract(text, {}, taxonomy)
    if (req.degree_types and req.grad_years) or client is None:
        return req
    llm = extract_with_llm(text, client)
    if llm is None:
        return req
    # Rules win on every field they resolved; the LLM only fills the gaps.
    req.degree_types = req.degree_types or llm.degree_types
    req.grad_years = req.grad_years or llm.grad_years
    if req.exp_years is None:
        req.exp_years = llm.exp_years
    req.extracted_by = "rules+llm"
    return req

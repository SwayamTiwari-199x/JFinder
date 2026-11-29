from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class RawJob:
    source: str
    source_id: str
    company: str
    title: str
    locations: list[str] = field(default_factory=list)
    remote: bool = False
    description: str = ""
    apply_url: str = ""
    posted_at: datetime | None = None


@dataclass
class Service:
    id: str
    kind: str = "openai"
    label: str = ""
    base_url: str = ""
    api_key: str = ""
    selected_model: str = ""
    allow_paid: bool = False
    key_state: str = "not checked"
    checked_at: str = ""


@dataclass
class Job:
    company: str
    title: str
    locations: list[str] = field(default_factory=list)
    remote: bool = False
    description: str = ""
    apply_url: str = ""
    posted_at: datetime | None = None
    stipend_min: int | None = None
    stipend_max: int | None = None
    stipend_period: str | None = None
    active: bool = True
    id: int | None = None


@dataclass
class Requirements:
    degree_types: set[str] = field(default_factory=set)
    grad_years: set[int] = field(default_factory=set)
    exp_years: int | None = None
    remote: bool | None = None
    stipend_min: int | None = None
    stipend_max: int | None = None
    skills: set[str] = field(default_factory=set)
    extracted_by: str = "rules"


@dataclass
class Profile:
    name: str = ""
    degree: str = ""
    specialisation: str = ""
    year_of_study: int | None = None
    graduation_year: int | None = None
    cities: list[str] = field(default_factory=list)
    remote_ok: bool = True
    experience_years: int = 0
    skills: set[str] = field(default_factory=set)


@dataclass
class Flag:
    field: str
    posting_value: str
    profile_value: str
    kind: str = "mismatch"


@dataclass
class Verdict:
    location_status: str
    eligibility: str
    flags: list[Flag] = field(default_factory=list)
    score: float = 0.0

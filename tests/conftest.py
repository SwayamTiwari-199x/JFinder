from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pytest


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "jfinder.db"


@pytest.fixture
def conn(db_path: Path) -> sqlite3.Connection:
    from jfinder.db import connect, init_schema

    c = connect(db_path)
    init_schema(c)
    return c


@pytest.fixture
def client(db_path: Path, tmp_path: Path):
    from fastapi.testclient import TestClient

    from jfinder.app import create_app

    app = create_app(db_path, tmp_path / "config.toml", tmp_path / "companies.toml")
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def now() -> datetime:
    return datetime(2026, 11, 27, 12, 0, 0)


@pytest.fixture
def seeded(conn: sqlite3.Connection, now: datetime):
    from jfinder.app import _save_profile
    from jfinder.ingest.store import insert_raw, save_requirements
    from jfinder.models import Profile, RawJob, Requirements

    _save_profile(
        conn,
        Profile(
            name="A",
            degree="BVOC",
            specialisation="AIDS",
            year_of_study=2,
            graduation_year=2028,
            cities=["mumbai"],
            remote_ok=True,
            skills={"python"},
        ),
    )

    def add(title: str, city: str, degree: str, year: int, description: str = "Python"):
        return insert_raw(
            conn,
            RawJob(
                source="workday",
                source_id=title,
                company="Acme",
                title=title,
                locations=[city],
                description=description,
                apply_url=f"https://acme.example/{title.replace(' ', '-')}",
            ),
            now,
        )

    eligible = add("Data Science Intern", "Mumbai", "ANY", 2028)
    borderline = add("Graduate Engineer Trainee", "Mumbai", "ENGINEERING_UG", 2028)
    far = add("Design Intern", "London", "ANY", 2028)

    save_requirements(
        conn, eligible, Requirements(degree_types={"ANY"}, grad_years={2028}, skills={"python"})
    )
    save_requirements(
        conn,
        borderline,
        Requirements(degree_types={"ENGINEERING_UG"}, grad_years={2028}, skills={"c"}),
    )
    save_requirements(conn, far, Requirements(degree_types={"ANY"}, grad_years={2028}))
    return {"eligible": eligible, "borderline": borderline, "far": far}

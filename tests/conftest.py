from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pytest


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    from jfinder.db import connect, init_schema

    c = connect(tmp_path / "test.db")
    init_schema(c)
    return c


@pytest.fixture
def now() -> datetime:
    return datetime(2026, 11, 27, 12, 0, 0)

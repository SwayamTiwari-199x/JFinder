from __future__ import annotations

import re
import sys
import tomllib
from functools import lru_cache
from pathlib import Path


def load_taxonomy(path: Path) -> dict[str, list[str]]:
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    return data.get("skills", {})


def _default_path() -> Path:
    candidates = [Path(__file__).resolve().parents[2] / "skills.toml", Path.cwd() / "skills.toml"]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.insert(0, Path(meipass) / "skills.toml")
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


@lru_cache(maxsize=1)
def default_taxonomy() -> dict[str, list[str]]:
    return load_taxonomy(_default_path())


@lru_cache(maxsize=8)
def _compiled(
    taxonomy_key: tuple[tuple[str, tuple[str, ...]], ...],
) -> list[tuple[str, re.Pattern]]:
    out = []
    for skill_id, aliases in taxonomy_key:
        terms = {skill_id, *aliases}
        body = "|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True))
        # Alnum-only lookarounds, so "c++", "c#", ".net" and "gd&t" still match.
        out.append((skill_id, re.compile(rf"(?<![a-z0-9])(?:{body})(?![a-z0-9])", re.IGNORECASE)))
    return out


def match_skills(text: str, taxonomy: dict[str, list[str]]) -> set[str]:
    key = tuple((k, tuple(v)) for k, v in taxonomy.items())
    return {skill_id for skill_id, rx in _compiled(key) if rx.search(text)}


def jaccard(a: set[str], b: set[str]) -> float:
    union = a | b
    return len(a & b) / len(union) if union else 0.0

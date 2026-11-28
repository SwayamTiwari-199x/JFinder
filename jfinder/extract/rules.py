from __future__ import annotations

import re

from jfinder.extract.skills import match_skills
from jfinder.models import Requirements

# Lowercase lookarounds keep "be" from matching B.E. and "abscond" from matching BSc.
_DEGREES: list[tuple[str, re.Pattern]] = [
    (
        "ENGINEERING_UG",
        re.compile(
            r"(?i:(?<![a-z0-9])b\.?\s?tech(?![a-z0-9]))"
            r"|(?<![A-Za-z0-9])B\.E\.?(?![A-Za-z0-9])"
            r"|(?<![A-Za-z0-9])BE(?![A-Za-z0-9])"
        ),
    ),
    ("BVOC", re.compile(r"(?i:(?<![a-z0-9])b\.?\s?voc(?![a-z0-9]))")),
    ("BCA", re.compile(r"(?i:(?<![a-z0-9])bca(?![a-z0-9]))")),
    ("MCA", re.compile(r"(?i:(?<![a-z0-9])mca(?![a-z0-9]))")),
    ("MTECH", re.compile(r"(?i:(?<![a-z0-9])m\.?\s?tech(?![a-z0-9]))")),
    ("MSC", re.compile(r"(?i:(?<![a-z0-9])m\.?\s?sc(?![a-z0-9]))")),
    ("BSC", re.compile(r"(?i:(?<![a-z0-9])b\.?\s?sc(?![a-z0-9]))")),
]
_ANY = re.compile(r"any\s+(?:graduate|discipline|stream|degree)|any\s+bachelor", re.I)

_BATCH_KEYWORD = re.compile(r"batch|graduat\w*|passout|passing\s+out|passing", re.I)
_BATCH_WINDOW = 30

_EXP_RANGE = re.compile(r"(\d+)\s*[-–]\s*(\d+)\s*\+?\s*years?", re.I)
_EXP_MIN = re.compile(r"(\d+)\s*\+?\s*years?", re.I)
_FRESHER = re.compile(r"\bfreshers?\b|no\s+(?:prior\s+)?experience", re.I)

_REMOTE = re.compile(r"\bremote\b|work\s+from\s+home|\bwfh\b", re.I)

_MONEY = re.compile(r"(?:₹|\brs\.?|\binr)\s*(\d[\d,]*)", re.I)
_MONEY_RANGE = re.compile(r"\s*(?:-|–|to)\s*(?:₹|\brs\.?|\binr)?\s*(\d[\d,]*)", re.I)


def _number(s: str) -> int:
    return int(s.replace(",", ""))


def _degrees(text: str) -> set[str]:
    if _ANY.search(text):
        return {"ANY"}
    return {name for name, rx in _DEGREES if rx.search(text)}


def _grad_years(text: str) -> set[int]:
    years: set[int] = set()
    for m in _BATCH_KEYWORD.finditer(text):
        window = text[max(0, m.start() - _BATCH_WINDOW) : m.end() + _BATCH_WINDOW]
        years |= {int(y) for y in re.findall(r"20\d\d", window)}
    return years


def _experience(text: str) -> int | None:
    m = _EXP_RANGE.search(text)
    if m:
        return int(m.group(2))
    m = _EXP_MIN.search(text)
    if m:
        return int(m.group(1))
    return 0 if _FRESHER.search(text) else None


def _stipend(text: str) -> tuple[int | None, int | None]:
    m = _MONEY.search(text)
    if not m:
        return None, None
    low = _number(m.group(1))
    rest = _MONEY_RANGE.search(text, m.end())
    return low, (_number(rest.group(1)) if rest else None)


def extract(text: str, meta: dict, taxonomy: dict[str, list[str]]) -> Requirements:
    low, high = _stipend(text)
    return Requirements(
        degree_types=_degrees(text),
        grad_years=_grad_years(text),
        exp_years=_experience(text),
        remote=True if _REMOTE.search(text) else None,
        stipend_min=low,
        stipend_max=high,
        skills=match_skills(text, taxonomy) if taxonomy else set(),
        extracted_by="rules",
    )

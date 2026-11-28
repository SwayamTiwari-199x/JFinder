from __future__ import annotations

import tomllib
from pathlib import Path

SEED = Path(__file__).resolve().parent.parent / "companies.seed.toml"

REQUIRED = {"workday": ("tenant", "wd", "site"), "greenhouse": ("token",), "lever": ("company",)}


def test_seed_parses_and_entries_are_complete():
    data = tomllib.loads(SEED.read_text(encoding="utf-8"))
    seen = set()
    for kind, fields in REQUIRED.items():
        for entry in data.get(kind, []):
            for field in fields:
                assert entry.get(field), f"{kind} entry missing {field}: {entry}"
            key = (kind, tuple(entry[f] for f in fields))
            assert key not in seen, f"duplicate {kind} entry: {entry}"
            seen.add(key)
    assert seen, "seed file lists no companies"

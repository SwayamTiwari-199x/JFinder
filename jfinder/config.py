from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Mapping


@dataclass
class Config:
    llm_provider: str = "groq"
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_model: str = "openai/gpt-oss-20b"
    llm_api_key: str = ""
    default_city: str = ""
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""

    @classmethod
    def load(cls, path: Path) -> Config:
        if not Path(path).exists():
            return cls()
        data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})

    def save(self, path: Path) -> None:
        lines = ["# JFinder config. Keep this file private: it holds your API key.", ""]
        for f in fields(self):
            value = getattr(self, f.name)
            lines.append(f"{f.name} = {json.dumps(value)}")
        Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")

    @classmethod
    def from_env(cls, base: Config, env: Mapping[str, str]) -> Config:
        out = Config(**{f.name: getattr(base, f.name) for f in fields(cls)})
        for field_name in ("llm_api_key", "llm_model", "adzuna_app_id", "adzuna_app_key"):
            key = f"JFINDER_{field_name.upper()}"
            if env.get(key):
                setattr(out, field_name, env[key])
        return out

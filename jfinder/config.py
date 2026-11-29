from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Mapping

from jfinder.models import Service


@dataclass
class Config:
    llm_provider: str = "groq"
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_model: str = "openai/gpt-oss-20b"
    llm_api_key: str = ""
    default_city: str = ""
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    services: list[Service] = field(default_factory=list)

    def active_services(self) -> list[Service]:
        if self.services or not self.llm_provider:
            return self.services
        return [
            Service(
                id=self.llm_provider,
                base_url=self.llm_base_url,
                api_key=self.llm_api_key,
                selected_model=self.llm_model,
            )
        ]

    @classmethod
    def load(cls, path: Path) -> Config:
        if not Path(path).exists():
            return cls()
        data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
        known = {f.name for f in fields(cls)}
        rows = {
            k: v for k, v in data.items() if k in known and k != "services"
        }
        rows["services"] = [Service(**row) for row in data.get("services", [])]
        cfg = cls(**rows)
        if not cfg.services and cfg.llm_provider:
            cfg.services = cfg.active_services()
        return cfg

    def save(self, path: Path) -> None:
        lines = ["# JFinder config. Keep this file private: it holds your API key.", ""]
        for f in fields(self):
            if f.name == "services":
                continue
            lines.append(f"{f.name} = {json.dumps(getattr(self, f.name))}")
        for service in self.services:
            lines.append("")
            lines.append("[[services]]")
            for f in fields(service):
                lines.append(f"{f.name} = {json.dumps(getattr(service, f.name))}")
        Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")

    @classmethod
    def from_env(cls, base: Config, env: Mapping[str, str]) -> Config:
        out = replace(base, services=[replace(s) for s in base.services])
        if not out.services and out.llm_provider:
            out.services = out.active_services()
        for field_name in ("llm_api_key", "llm_model", "adzuna_app_id", "adzuna_app_key"):
            key = f"JFINDER_{field_name.upper()}"
            if env.get(key):
                setattr(out, field_name, env[key])
        if out.services and (env.get("JFINDER_LLM_API_KEY") or env.get("JFINDER_LLM_MODEL")):
            if env.get("JFINDER_LLM_API_KEY"):
                out.services[0].api_key = env["JFINDER_LLM_API_KEY"]
            if env.get("JFINDER_LLM_MODEL"):
                out.services[0].selected_model = env["JFINDER_LLM_MODEL"]
        for service in out.services:
            prefix = f"JFINDER_{service.id.upper().replace('-', '_')}"
            if env.get(f"{prefix}_API_KEY"):
                service.api_key = env[f"{prefix}_API_KEY"]
            if env.get(f"{prefix}_MODEL"):
                service.selected_model = env[f"{prefix}_MODEL"]
        return out

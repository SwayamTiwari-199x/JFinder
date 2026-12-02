from __future__ import annotations

import tomllib
from collections.abc import Iterable, Mapping
from pathlib import Path

_CATALOG_PATH = Path(__file__).with_name("model_catalog.toml")


def load_catalog(path: Path | None = None) -> dict[str, dict]:
    with Path(path or _CATALOG_PATH).open("rb") as f:
        return tomllib.load(f)


def is_free(service_id: str, model_id: str) -> bool:
    if service_id == "openrouter":
        return model_id.endswith(":free")
    if service_id in {"anthropic", "custom"}:
        return False
    for row in load_catalog().get(service_id, {}).get("models", []):
        if row["id"] == model_id:
            return bool(row.get("free", False))
    return False


def models_for(service_id: str, extra_ids: Iterable[str] = ()) -> list[dict]:
    bundled = load_catalog().get(service_id, {}).get("models", [])
    rows: dict[str, dict] = {}
    for model in bundled:
        rows[model["id"]] = {
            "id": model["id"],
            "label": model.get("label", model["id"]),
            "free": is_free(service_id, model["id"]),
            "rank": int(model.get("rank", 99)),
        }
    for model_id in extra_ids:
        if model_id not in rows:
            rows[model_id] = {
                "id": model_id,
                "label": model_id,
                "free": is_free(service_id, model_id),
                "rank": 99,
            }
    return sorted(rows.values(), key=lambda r: (r["rank"], r["id"]))


def status_label(status: int, kind: str) -> str:
    if 200 <= status < 300:
        return "valid"
    if status in (401, 403):
        return "invalid key"
    if status == 429:
        return "busy (429)"
    if status in (404, 405) and kind == "custom":
        return "not checked"
    if status == 404 and kind == "model":
        return "model unavailable"
    if 500 <= status < 600:
        return f"server error ({status})"
    return f"http error ({status})"


def parse_allowance(
    service_id: str,
    headers: Mapping[str, str],
    body: Mapping[str, object] | None = None,
) -> str:
    lower = {str(k).lower(): v for k, v in headers.items()}
    if service_id == "groq":
        remaining = lower.get("x-ratelimit-remaining-tokens")
        if str(remaining).isdigit():
            return f"{remaining} tokens left"
    elif service_id == "anthropic":
        remaining = lower.get("anthropic-ratelimit-tokens-remaining")
        if str(remaining).isdigit():
            return f"{remaining} tokens left"
    elif service_id == "openrouter" and isinstance(body, Mapping):
        data = body.get("data")
        if isinstance(data, Mapping):
            free = data.get("free_model_daily_requests")
            if isinstance(free, Mapping) and str(free.get("remaining", "")).isdigit():
                return f"{free['remaining']} free requests left"
    return ""

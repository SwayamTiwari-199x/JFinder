from __future__ import annotations

import time
from dataclasses import replace

import httpx

from jfinder.llm.adapters import LLMError, adapter_for
from jfinder.model_catalog import is_free, load_catalog, models_for
from jfinder.models import Service

_FIXED_MESSAGE = (
    "Free tokens have run out. JFinder did not switch to a paid model. "
    "Add another free key or try again later."
)


class FreeTokensExhausted(Exception):
    message = _FIXED_MESSAGE

    def __init__(self, message: str = _FIXED_MESSAGE):
        self.message = message
        super().__init__(message)


class Router:
    def __init__(
        self,
        services: list[Service],
        catalog: dict | None = None,
        http: httpx.Client | None = None,
        cooldown: int = 60,
        extra_models: dict[str, list[str]] | None = None,
    ):
        self.services = services
        self.catalog = catalog or load_catalog()
        self.http = http or httpx.Client(timeout=60)
        self.cooldown = cooldown
        self._cooldown_until: dict[tuple[str, str], float] = {}
        self._extra_models = {sid: list(ids) for sid, ids in (extra_models or {}).items()}
        self._adapters: dict[str, object] = {}
        self._status: dict[str, dict[str, str]] = {
            service.id: {
                "key": service.key_state or "not checked",
                "model": "available",
                "allowance": "tokens unknown",
            }
            for service in services
        }

    def _entry(self, service_id: str) -> dict:
        entry = self.catalog.get(service_id, {})
        return entry if isinstance(entry, dict) else {}

    def _adapter(self, service: Service):
        if service.id not in self._adapters:
            entry = self._entry(service.id)
            resolved = service
            if not resolved.base_url and entry.get("base_url"):
                resolved = replace(resolved, base_url=entry["base_url"])
            if not resolved.kind and entry.get("kind"):
                resolved = replace(resolved, kind=entry["kind"])
            self._adapters[service.id] = adapter_for(resolved, self.http)
        return self._adapters[service.id]

    def _candidates(self):
        for service in self.services:
            models = models_for(service.id, self._extra_models.get(service.id, ()))
            ids: list[str] = []
            if service.selected_model and is_free(service.id, service.selected_model):
                ids.append(service.selected_model)
            ids.extend(
                row["id"]
                for row in models
                if row["free"] and row["id"] != service.selected_model
            )
            for model in ids:
                yield service, model

    def _set(self, service_id: str, **values: str) -> None:
        self._status.setdefault(
            service_id, {"key": "not checked", "model": "available", "allowance": "tokens unknown"}
        ).update(values)

    def complete_json(self, system: str, user: str) -> dict:
        limited = True
        last_label = ""
        broken: set[str] = set()
        for service, model in self._candidates():
            if service.id in broken:
                continue
            key = (service.id, model)
            now = time.monotonic()
            if self._cooldown_until.get(key, 0) > now:
                continue
            adapter = self._adapter(service)
            adapter.allowance = ""
            try:
                result = adapter.complete_json(model, system, user)
            except LLMError as error:
                label = error.label
                last_label = label
                if label == "busy (429)":
                    self._cooldown_until[key] = time.monotonic() + self.cooldown
                    self._set(service.id, key="busy (429)", model="busy (429)")
                elif label == "invalid key":
                    limited = False
                    broken.add(service.id)
                    self._set(service.id, key="invalid key", model="tokens unknown")
                else:
                    limited = False
                    model_label = (
                        "model unavailable" if label == "model unavailable" else "tokens unknown"
                    )
                    self._set(service.id, model=model_label)
                continue

            allowance = adapter.allowance or "tokens unknown"
            if allowance.startswith("0 "):
                self._cooldown_until[key] = time.monotonic() + self.cooldown
                model_label = "tokens out"
            else:
                model_label = "available"
            self._set(service.id, key="valid", model=model_label, allowance=allowance)
            return result

        if limited:
            raise FreeTokensExhausted()
        raise LLMError(last_label)

    def status(self) -> dict[str, dict[str, str]]:
        return {service_id: dict(row) for service_id, row in self._status.items()}

    def apply_check(self, service_id: str, key_state: str, allowance: str) -> None:
        self._set(service_id, key=key_state, allowance=allowance or "tokens unknown")

    def refresh_models(self, service_id: str) -> list[dict]:
        service = next((s for s in self.services if s.id == service_id), None)
        if service is None:
            return models_for(service_id)
        self._extra_models[service_id] = self._adapter(service).list_models()
        return models_for(service_id, self._extra_models[service_id])

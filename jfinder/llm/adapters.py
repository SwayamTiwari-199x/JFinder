from __future__ import annotations

import json

import httpx

from jfinder.model_catalog import load_catalog, parse_allowance, status_label
from jfinder.models import Service


class LLMError(Exception):
    def __init__(self, label: str):
        self.label = label
        super().__init__(label)


def _model_ids(body: object) -> list[str]:
    rows = body.get("data") if isinstance(body, dict) else body
    if not isinstance(rows, list):
        return []
    return [
        row["id"] for row in rows if isinstance(row, dict) and isinstance(row.get("id"), str)
    ]


def _fail(exc: Exception, kind: str) -> LLMError:
    if isinstance(exc, httpx.TimeoutException):
        return LLMError("timed out")
    if isinstance(exc, httpx.RequestError):
        return LLMError("network error")
    if isinstance(exc, httpx.HTTPStatusError):
        return LLMError(status_label(exc.response.status_code, kind))
    return LLMError("bad response")


class OpenAICompatibleAdapter:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        http: httpx.Client | None = None,
        kind: str = "openai",
        service_id: str = "",
    ):
        self.base_url = base_url
        self.api_key = api_key
        self.http = http or httpx.Client(timeout=60)
        self.kind = kind
        self.service_id = service_id
        self.allowance = ""

    def _url(self, path: str) -> str:
        return f"{self.base_url.rstrip('/')}{path}"

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"}

    def _path(self, field: str, default: str) -> str:
        catalog = load_catalog().get(self.service_id, {})
        return catalog.get(field, default)

    def complete_json(self, model: str, system: str, user: str) -> dict:
        payload: dict = {
            "model": model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user[:8000]},
            ],
        }
        for attempt in range(2):
            try:
                resp = self.http.post(
                    self._url("/chat/completions"), json=payload, headers=self._headers()
                )
                if resp.status_code == 400 and attempt == 0 and "response_format" in payload:
                    payload.pop("response_format")
                    continue
                resp.raise_for_status()
                self.allowance = parse_allowance(self.service_id, dict(resp.headers))
                content = resp.json()["choices"][0]["message"]["content"]
                return json.loads(content)
            except json.JSONDecodeError:
                if attempt == 0:
                    continue
                raise LLMError("bad response") from None
            except (KeyError, TypeError, ValueError):
                raise LLMError("bad response") from None
            except (httpx.HTTPStatusError, httpx.TimeoutException, httpx.RequestError) as exc:
                raise _fail(exc, "model") from None
        raise LLMError("bad response")

    def check_key(self) -> tuple[str, str]:
        kind = "custom" if self.service_id == "custom" else self.kind
        try:
            resp = self.http.get(
                self._url(self._path("key_check_path", "/models")), headers=self._headers()
            )
            resp.raise_for_status()
        except (httpx.HTTPStatusError, httpx.TimeoutException, httpx.RequestError) as exc:
            return _fail(exc, kind).label, ""
        try:
            body = resp.json()
        except ValueError:
            body = {}
        allowance = parse_allowance(
            self.service_id, dict(resp.headers), body if isinstance(body, dict) else None
        )
        return "valid", allowance

    def list_models(self) -> list[str]:
        try:
            resp = self.http.get(
                self._url(self._path("models_path", "/models")), headers=self._headers()
            )
            resp.raise_for_status()
            body = resp.json()
        except (httpx.HTTPStatusError, httpx.TimeoutException, httpx.RequestError, ValueError):
            return []
        return _model_ids(body)


class AnthropicAdapter:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        http: httpx.Client | None = None,
        service_id: str = "anthropic",
    ):
        self.base_url = base_url
        self.api_key = api_key
        self.http = http or httpx.Client(timeout=60)
        self.service_id = service_id
        self.allowance = ""

    def _url(self, path: str) -> str:
        return f"{self.base_url.rstrip('/')}{path}"

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "anthropic-version": "2023-06-01",
        }

    def complete_json(self, model: str, system: str, user: str) -> dict:
        payload = {
            "model": model,
            "max_tokens": 1024,
            "temperature": 0,
            "system": system,
            "messages": [{"role": "user", "content": user[:8000]}],
        }
        for _ in range(2):
            try:
                resp = self.http.post(
                    self._url("/v1/messages"), json=payload, headers=self._headers()
                )
                resp.raise_for_status()
                self.allowance = parse_allowance(self.service_id, dict(resp.headers))
                text = resp.json()["content"][0]["text"]
                return json.loads(text)
            except json.JSONDecodeError:
                continue
            except (KeyError, TypeError, ValueError):
                raise LLMError("bad response") from None
            except (httpx.HTTPStatusError, httpx.TimeoutException, httpx.RequestError) as exc:
                raise _fail(exc, "model") from None
        raise LLMError("bad response")

    def check_key(self) -> tuple[str, str]:
        try:
            resp = self.http.get(
                self._url(self._path("key_check_path", "/v1/models")), headers=self._headers()
            )
            resp.raise_for_status()
        except (httpx.HTTPStatusError, httpx.TimeoutException, httpx.RequestError) as exc:
            return _fail(exc, "openai").label, ""
        try:
            body = resp.json()
        except ValueError:
            body = {}
        allowance = parse_allowance(
            self.service_id, dict(resp.headers), body if isinstance(body, dict) else None
        )
        return "valid", allowance

    def _path(self, field: str, default: str) -> str:
        return load_catalog().get(self.service_id, {}).get(field, default)

    def list_models(self) -> list[str]:
        try:
            resp = self.http.get(
                self._url(self._path("models_path", "/v1/models")), headers=self._headers()
            )
            resp.raise_for_status()
            body = resp.json()
        except (httpx.HTTPStatusError, httpx.TimeoutException, httpx.RequestError, ValueError):
            return []
        return _model_ids(body)


def adapter_for(
    service: Service, http: httpx.Client
) -> OpenAICompatibleAdapter | AnthropicAdapter:
    if service.kind == "anthropic":
        return AnthropicAdapter(service.base_url, service.api_key, http, service_id=service.id)
    return OpenAICompatibleAdapter(
        service.base_url, service.api_key, http, service.kind, service_id=service.id
    )

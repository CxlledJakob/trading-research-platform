"""HTTP access for provider adapters."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from decimal import Decimal
from typing import Protocol

from app.infrastructure.providers.errors import ProviderError

_USER_AGENT = "trading-research-platform/0.1"
_TIMEOUT_SECONDS = 30
_RETRY_STATUS = 429
_RETRY_SECONDS = 60


class HttpTransport(Protocol):
    """GET JSON. Implementations raise ``ProviderError`` on HTTP failures."""

    def get_json(
        self,
        url: str,
        headers: Mapping[str, str],
        secrets: tuple[str, ...],
    ) -> object:
        """Return the parsed JSON body."""


class UrllibTransport:
    """Stdlib HTTP client. A 429 response is retried once."""

    def __init__(
        self,
        sleep: Callable[[int], None] = time.sleep,
        timeout: int = _TIMEOUT_SECONDS,
    ) -> None:
        self._sleep = sleep
        self._timeout = timeout

    def get_json(
        self,
        url: str,
        headers: Mapping[str, str],
        secrets: tuple[str, ...],
    ) -> object:
        request = urllib.request.Request(
            url,
            headers={"User-Agent": _USER_AGENT, **headers},
        )
        for attempt in (1, 2):
            try:
                with urllib.request.urlopen(request, timeout=self._timeout) as response:
                    raw = response.read().decode("utf-8", errors="replace")
                    status = response.status
            except urllib.error.HTTPError as exc:
                raw = exc.read().decode("utf-8", errors="replace")
                status = exc.code
            except urllib.error.URLError as exc:
                raise ProviderError(redact(str(exc.reason), secrets)) from exc
            if status == _RETRY_STATUS and attempt == 1:
                self._sleep(_RETRY_SECONDS)
                continue
            if status >= 400:
                detail = raw[:300] if raw else str(status)
                raise ProviderError(redact(f"HTTP {status}: {detail}", secrets))
            return _parse_json(raw, secrets)
        raise ProviderError("provider request was rate limited")


def require_env(name: str) -> str:
    """Read a credential from the environment without echoing its value."""
    value = os.environ.get(name, "").strip()
    if not value:
        raise ProviderError(f"{name} is not set")
    return value


def redact(text: str, secrets: tuple[str, ...]) -> str:
    """Remove known secret values from provider error text."""
    cleaned = text
    for secret in secrets:
        if secret:
            cleaned = cleaned.replace(secret, "[redacted]")
    return cleaned


def _parse_json(raw: str, secrets: tuple[str, ...]) -> object:
    if not raw:
        return None
    try:
        return json.loads(raw, parse_float=Decimal, parse_int=Decimal)
    except json.JSONDecodeError as exc:
        raise ProviderError(redact("provider response was not JSON", secrets)) from exc


class PacedTransport:
    """Wait between HTTP calls so a free-tier limit is not exceeded."""

    def __init__(
        self,
        inner: HttpTransport,
        delay_seconds: float,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._inner = inner
        self._delay_seconds = delay_seconds
        self._sleep = sleep
        self._monotonic = monotonic
        self._last: float | None = None

    def get_json(
        self,
        url: str,
        headers: Mapping[str, str],
        secrets: tuple[str, ...],
    ) -> object:
        if self._last is not None:
            remaining = self._delay_seconds - (self._monotonic() - self._last)
            if remaining > 0:
                self._sleep(remaining)
        try:
            return self._inner.get_json(url, headers, secrets)
        finally:
            self._last = self._monotonic()

"""Pure classification for provider probe observations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

MIN_HISTORY_DAYS = 5 * 365
STALE_DAYS = 14


@dataclass(frozen=True, slots=True)
class Observation:
    """One provider/timeframe probe result. Dates are ISO calendar dates."""

    provider: str
    symbol: str
    timeframe: str
    provider_symbol: str
    sample_bars: int
    history_start: str | None
    history_end: str | None
    adjustment: str
    timezone: str
    note: str
    ohlcv: bool = True

    def as_dict(self) -> dict[str, object]:
        return {
            "provider": self.provider,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "provider_symbol": self.provider_symbol,
            "sample_bars": self.sample_bars,
            "history_start": self.history_start,
            "history_end": self.history_end,
            "adjustment": self.adjustment,
            "timezone": self.timezone,
            "note": self.note,
            "ohlcv": self.ohlcv,
        }


def classify(observation: Observation, today: date) -> str:
    """Return AVAILABLE, PARTIAL, or UNAVAILABLE.

    AVAILABLE means a bar was returned and the span covers at least five years
    through a recent end date. A shorter, stale, or incomplete span is PARTIAL.
    """
    if observation.sample_bars <= 0 and (
        observation.history_start is None or observation.history_end is None
    ):
        return "UNAVAILABLE"
    if observation.history_start is None or observation.history_end is None:
        return "PARTIAL"
    start = _parse_date(observation.history_start)
    end = _parse_date(observation.history_end)
    if start is None or end is None or end < start:
        return "PARTIAL"
    if (end - start).days < MIN_HISTORY_DAYS:
        return "PARTIAL"
    if (today - end).days > STALE_DAYS:
        return "PARTIAL"
    if not observation.ohlcv:
        return "PARTIAL"
    return "AVAILABLE"


def redact_secrets(text: str, secrets: tuple[str, ...]) -> str:
    """Remove known secret values from text that may be stored or printed."""
    redacted = text
    for secret in secrets:
        if secret:
            redacted = redacted.replace(secret, "[redacted]")
    return redacted


def _parse_date(value: str) -> date | None:
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None

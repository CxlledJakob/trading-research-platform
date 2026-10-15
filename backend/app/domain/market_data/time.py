"""UTC timestamps for market data."""

from __future__ import annotations

from datetime import datetime, timezone


def to_utc(moment: datetime) -> datetime:
    """Return ``moment`` as a timezone-aware UTC datetime.

    A naive timestamp is rejected. V1 does not guess a market timezone here.
    """
    if not isinstance(moment, datetime):
        raise TypeError("timestamp must be a datetime")
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("timestamp must be timezone-aware")
    return moment.astimezone(timezone.utc)

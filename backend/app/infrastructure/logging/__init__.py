"""Standard-library logging setup.

Log timestamps are UTC, matching the platform clock used for market data.
"""

from __future__ import annotations

import logging
import time

from app.infrastructure.config import load_settings

_LOG_FORMAT = "%(asctime)sZ %(levelname)s %(name)s %(message)s"
_DATE_FORMAT = "%Y-%m-%dT%H:%M:%S"
_LEVELS = {
    "CRITICAL": logging.CRITICAL,
    "ERROR": logging.ERROR,
    "WARNING": logging.WARNING,
    "INFO": logging.INFO,
    "DEBUG": logging.DEBUG,
}


def configure_logging(level: str | None = None) -> None:
    """Configure the root logger, replacing existing root handlers."""
    root = logging.getLogger()
    handler = logging.StreamHandler()
    formatter = logging.Formatter(fmt=_LOG_FORMAT, datefmt=_DATE_FORMAT)
    formatter.converter = time.gmtime
    handler.setFormatter(formatter)
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(_resolve_level(level))


def _resolve_level(level: str | None) -> int:
    raw_level = load_settings().log_level if level is None else level
    resolved = raw_level.strip().upper()
    numeric_level = _LEVELS.get(resolved)
    if numeric_level is None:
        supported = ", ".join(sorted(_LEVELS))
        raise ValueError(
            f"Unsupported log level {raw_level!r}. Supported levels: {supported}"
        )
    return numeric_level

"""Local process configuration.

Settings come from the process environment. A local ``.env`` file can be
applied explicitly through :func:`load_env_file`. Existing environment
variables are left unchanged. Provider credentials are not defined here.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

LOG_LEVEL_ENV = "TRP_LOG_LEVEL"
_DEFAULT_LOG_LEVEL = "INFO"
_ENV_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


@dataclass(frozen=True, slots=True)
class Settings:
    """Process settings used by the development baseline."""

    log_level: str


def load_settings() -> Settings:
    """Read the current process settings."""
    raw_level = os.environ.get(LOG_LEVEL_ENV, "").strip()
    if not raw_level:
        raw_level = _DEFAULT_LOG_LEVEL
    return Settings(log_level=raw_level)


def load_env_file(path: Path) -> None:
    """Apply a ``.env`` file without overriding existing variables.

    A missing file is ignored. A malformed file raises ``ValueError`` before
    any variable from that file is written.
    """
    file_path = Path(path)
    if not file_path.is_file():
        return
    parsed = _parse_env_file(file_path)
    for key, value in parsed.items():
        os.environ.setdefault(key, value)


def _parse_env_file(path: Path) -> dict[str, str]:
    parsed: dict[str, str] = {}
    text = path.read_text(encoding="utf-8")
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        entry = _parse_env_line(raw_line, path, line_number)
        if entry is None:
            continue
        key, value = entry
        parsed[key] = value
    return parsed


def _parse_env_line(
    raw_line: str,
    path: Path,
    line_number: int,
) -> tuple[str, str] | None:
    line = raw_line.strip()
    if not line or line.startswith("#"):
        return None
    if line.startswith("export "):
        line = line.removeprefix("export ").strip()
    if "=" not in line:
        raise ValueError(f"Invalid environment entry in {path} at line {line_number}")
    key, value = line.split("=", 1)
    key = key.strip()
    if _ENV_KEY.fullmatch(key) is None:
        raise ValueError(
            f"Invalid environment variable name {key!r} in {path} at line {line_number}"
        )
    return key, _unquote(value.strip())


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value

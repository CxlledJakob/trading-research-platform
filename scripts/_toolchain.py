"""Shared helpers for the local quality commands."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
_UV_INSTALL_HELP = (
    "uv wurde nicht gefunden. Installationsanleitung: https://docs.astral.sh/uv/"
)


def run_uv(*args: str) -> int:
    """Run a uv command in the backend project. Return its exit code."""
    try:
        completed = subprocess.run(
            ["uv", *args],
            cwd=BACKEND_DIR,
            check=False,
        )
    except FileNotFoundError:
        print(_UV_INSTALL_HELP, file=sys.stderr)
        return 127
    return completed.returncode

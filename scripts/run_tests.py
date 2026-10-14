"""Run the backend test suite."""

from __future__ import annotations

from scripts._toolchain import run_uv


def main() -> int:
    return run_uv("run", "pytest")


if __name__ == "__main__":
    raise SystemExit(main())

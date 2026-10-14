"""Run Ruff lint and format checks for the backend and the quality scripts."""

from __future__ import annotations

from scripts._toolchain import run_uv

_PATHS = ["app", "tests", "../scripts"]


def main() -> int:
    check_code = run_uv("run", "ruff", "check", *_PATHS)
    if check_code != 0:
        return check_code
    return run_uv("run", "ruff", "format", "--check", *_PATHS)


if __name__ == "__main__":
    raise SystemExit(main())

"""Run the WP0 quality commands: Ruff and pytest."""

from __future__ import annotations

from scripts.lint import main as lint_main
from scripts.run_tests import main as run_tests_main


def main() -> int:
    lint_code = lint_main()
    if lint_code != 0:
        return lint_code
    return run_tests_main()


if __name__ == "__main__":
    raise SystemExit(main())

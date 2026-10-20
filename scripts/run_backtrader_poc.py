"""Run the WP01 Backtrader comparison and write the case table.

Requires the ``poc`` dependency group (``uv sync --group poc`` in
``backend``). Run from the repository root with ``backend`` on the path::

    $env:PYTHONPATH = "backend"
    backend/.venv/Scripts/python.exe -m scripts.run_backtrader_poc
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=SyntaxWarning, module="backtrader")

from scripts.backtrader_poc.report import render_markdown, run_all  # noqa: E402

OUTPUT = (
    Path(__file__).resolve().parents[1] / "docs" / "v2" / "wp01-backtrader-cases.md"
)


def main() -> int:
    outcomes = run_all()
    OUTPUT.write_text(render_markdown(outcomes), encoding="utf-8")
    unexpected = [outcome.case.key for outcome in outcomes if not outcome.as_expected]
    print(f"{len(outcomes)} Fälle geschrieben nach {OUTPUT}")
    if unexpected:
        print("Unerwartet:", ", ".join(unexpected))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Run every case in both engines and render the result table."""

from __future__ import annotations

from dataclasses import dataclass

from scripts.backtrader_poc.cases import CASES, Case
from scripts.backtrader_poc.compare import PocFill, same_fills
from scripts.backtrader_poc.ours import run_ours
from scripts.backtrader_poc.theirs import run_theirs


@dataclass(frozen=True, slots=True)
class Outcome:
    case: Case
    ours: tuple[PocFill, ...]
    theirs: tuple[PocFill, ...]
    closed_at_end: bool

    @property
    def equal(self) -> bool:
        return same_fills(self.ours, self.theirs)

    @property
    def as_expected(self) -> bool:
        return self.equal == self.case.expected_equal


def run_all() -> tuple[Outcome, ...]:
    outcomes = []
    for case in CASES:
        ours, result = run_ours(case)
        outcomes.append(Outcome(case, ours, run_theirs(case), result.closed_at_end))
    return tuple(outcomes)


def render_markdown(outcomes: tuple[Outcome, ...]) -> str:
    lines = [
        "# WP01 · Vergleichsfälle V1-Engine gegen Backtrader",
        "",
        "Erzeugt mit `python -m scripts.run_backtrader_poc`. Jeder Fall kauft "
        "10 Stück bei 10000 Startkapital. Zeiten in UTC, Format MM-TT hh:mm.",
        "",
        "| Fall | Gruppe | Situation | V1 | Backtrader | Ergebnis | Ursache |",
        "|---|---|---|---|---|---|---|",
    ]
    for outcome in outcomes:
        case = outcome.case
        result = "gleich" if outcome.equal else "abweichend"
        if not outcome.as_expected:
            result += " (unerwartet)"
        lines.append(
            f"| {case.key} | {case.group} | {case.title} | "
            f"{_fills(outcome.ours)} | {_fills(outcome.theirs)} | "
            f"{result} | {case.reason} |"
        )
    equal = sum(outcome.equal for outcome in outcomes)
    lines += [
        "",
        f"{equal} von {len(outcomes)} Fällen stimmen Fill für Fill überein. "
        f"{len(outcomes) - equal} weichen ab, jeweils mit benannter Ursache.",
        "",
    ]
    return "\n".join(lines)


def _fills(fills: tuple[PocFill, ...]) -> str:
    return "<br>".join(fill.label() for fill in fills) or "keine"

"""WP01: the V1 engine against Backtrader on the five defined cases.

The cases document where both engines agree and where V1 semantics differ.
A changed outcome means either engine changed and needs an explanation.
"""

from pathlib import Path

import pytest

pytest.importorskip("backtrader")

from scripts.backtrader_poc.cases import CASES  # noqa: E402
from scripts.backtrader_poc.report import render_markdown, run_all  # noqa: E402

_APP = Path(__file__).resolve().parents[2] / "app"


@pytest.fixture(scope="module")
def outcomes():
    return {outcome.case.key: outcome for outcome in run_all()}


@pytest.mark.parametrize("key", [case.key for case in CASES])
def test_each_case_matches_its_documented_outcome(key: str, outcomes) -> None:
    outcome = outcomes[key]

    assert outcome.equal is outcome.case.expected_equal
    assert outcome.closed_at_end is False


def test_the_five_planned_groups_are_covered() -> None:
    assert {case.group for case in CASES} == {
        "Buy/Sell",
        "SL/TP",
        "Trailing",
        "4H-Intrabar",
        "Commission/Slippage",
    }


def test_a_gap_fills_at_the_stop_in_v1_and_at_the_open_in_backtrader(
    outcomes,
) -> None:
    gap = outcomes["2c"]

    assert gap.ours[-1].price == 90
    assert gap.theirs[-1].price == 85


def test_v1_trails_the_high_and_backtrader_the_close(outcomes) -> None:
    trail = outcomes["3"]

    assert (trail.ours[-1].price, trail.ours[-1].timestamp.day) == (102, 4)
    assert (trail.theirs[-1].price, trail.theirs[-1].timestamp.day) == (99, 5)


def test_four_hour_bars_change_the_answer_for_both_engines(outcomes) -> None:
    assert outcomes["4a"].ours[-1].kind == "target"
    assert outcomes["4b"].ours[-1].kind == "stop"


def test_the_report_lists_every_case(outcomes) -> None:
    text = render_markdown(tuple(outcomes.values()))

    for key in outcomes:
        assert f"| {key} |" in text
    assert "unerwartet" not in text


def test_the_application_does_not_import_backtrader() -> None:
    offenders = [
        path.relative_to(_APP).as_posix()
        for path in _APP.rglob("*.py")
        if "backtrader" in path.read_text(encoding="utf-8")
    ]

    assert offenders == []

"""Rolling walk-forward windows."""

import pytest

from app.domain.research.walkforward import walk_forward_windows


def test_three_folds_tile_the_tail() -> None:
    windows = walk_forward_windows(12)

    assert [(item.train_at, item.train_bars) for item in windows] == [
        (0, 6),
        (2, 6),
        (4, 6),
    ]
    assert [(item.test_at, item.test_bars) for item in windows] == [
        (6, 2),
        (8, 2),
        (10, 2),
    ]
    assert windows[-1].test_at + windows[-1].test_bars == 12
    covered = [
        index
        for item in windows
        for index in range(item.test_at, item.test_at + item.test_bars)
    ]
    assert covered == list(range(6, 12))


def test_ten_bars_keep_an_in_sample_twice_the_out_of_sample() -> None:
    windows = walk_forward_windows(10)

    assert len(windows) == 3
    assert {item.train_bars for item in windows} == {4}
    assert {item.test_bars for item in windows} == {2}


def test_a_remainder_stays_in_the_in_sample_window() -> None:
    windows = walk_forward_windows(14)

    assert windows[0].train_bars == 8
    assert windows[0].test_bars == 2
    assert windows[-1].test_at + windows[-1].test_bars == 14


def test_a_short_series_is_rejected() -> None:
    with pytest.raises(ValueError, match="at least 10"):
        walk_forward_windows(9)

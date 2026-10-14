"""Tests for the baseline logging setup."""

import logging
import time

import pytest

from app.infrastructure.logging import configure_logging


@pytest.fixture(autouse=True)
def _restore_root_logger():
    root = logging.getLogger()
    previous_handlers = list(root.handlers)
    previous_level = root.level
    yield
    root.handlers.clear()
    root.handlers.extend(previous_handlers)
    root.setLevel(previous_level)


def test_configure_logging_uses_utc_and_requested_level(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("TRP_LOG_LEVEL", raising=False)

    configure_logging("DEBUG")

    root = logging.getLogger()
    formatter = root.handlers[0].formatter
    assert root.level == logging.DEBUG
    assert len(root.handlers) == 1
    assert formatter is not None
    assert formatter.converter is time.gmtime


def test_configure_logging_reads_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRP_LOG_LEVEL", "warning")

    configure_logging()

    assert logging.getLogger().level == logging.WARNING


def test_explicit_level_overrides_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRP_LOG_LEVEL", "DEBUG")

    configure_logging("ERROR")

    assert logging.getLogger().level == logging.ERROR


def test_configure_logging_rejects_unknown_level() -> None:
    with pytest.raises(ValueError, match="UNSUPPORTED"):
        configure_logging("UNSUPPORTED")

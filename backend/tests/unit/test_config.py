"""Tests for local environment loading."""

import os

import pytest

from app.infrastructure.config import load_env_file, load_settings

_EXAMPLE_KEYS = (
    "TRP_EXAMPLE_A",
    "TRP_EXAMPLE_B",
    "TRP_EXAMPLE_C",
    "TRP_EXAMPLE_PARTIAL",
)


@pytest.fixture
def clear_example_env(monkeypatch: pytest.MonkeyPatch):
    for key in _EXAMPLE_KEYS:
        monkeypatch.delenv(key, raising=False)
    yield
    for key in _EXAMPLE_KEYS:
        os.environ.pop(key, None)


def test_load_settings_defaults_to_info(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TRP_LOG_LEVEL", raising=False)

    assert load_settings().log_level == "INFO"


def test_load_settings_reads_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRP_LOG_LEVEL", " debug ")

    assert load_settings().log_level == "debug"


def test_load_settings_treats_blank_environment_as_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TRP_LOG_LEVEL", "   ")

    assert load_settings().log_level == "INFO"


def test_missing_env_file_is_ignored(tmp_path) -> None:
    load_env_file(tmp_path / "missing.env")


def test_load_env_file_sets_new_values(tmp_path, clear_example_env) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "# comment",
                "",
                "export TRP_EXAMPLE_A=alpha",
                'TRP_EXAMPLE_B="beta"',
                "TRP_EXAMPLE_C='gamma'",
                "TRP_EXAMPLE_A=replaced",
            ]
        ),
        encoding="utf-8",
    )

    load_env_file(env_file)

    assert os.environ["TRP_EXAMPLE_A"] == "replaced"
    assert os.environ["TRP_EXAMPLE_B"] == "beta"
    assert os.environ["TRP_EXAMPLE_C"] == "gamma"


def test_load_env_file_does_not_override_existing_values(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("TRP_EXAMPLE_EXISTING=from-file\n", encoding="utf-8")
    monkeypatch.setenv("TRP_EXAMPLE_EXISTING", "already-set")

    load_env_file(env_file)

    assert os.environ["TRP_EXAMPLE_EXISTING"] == "already-set"


def test_malformed_env_file_does_not_apply_values(tmp_path, clear_example_env) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("TRP_EXAMPLE_PARTIAL=value\nnot-an-entry\n", encoding="utf-8")

    with pytest.raises(ValueError, match="line 2"):
        load_env_file(env_file)

    assert "TRP_EXAMPLE_PARTIAL" not in os.environ


def test_invalid_variable_name_does_not_apply_values(
    tmp_path, clear_example_env
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("TRP_EXAMPLE_PARTIAL=value\nBAD KEY=nope\n", encoding="utf-8")

    with pytest.raises(ValueError, match="BAD KEY"):
        load_env_file(env_file)

    assert "TRP_EXAMPLE_PARTIAL" not in os.environ

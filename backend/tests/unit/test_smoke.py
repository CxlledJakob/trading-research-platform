"""Smoke test for the installed backend package."""

import app


def test_app_package_imports() -> None:
    assert isinstance(app.__version__, str)
    assert app.__version__

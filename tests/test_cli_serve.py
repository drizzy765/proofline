"""``proofline serve`` help text. The command does not read the CoinGecko key."""

from __future__ import annotations

import inspect

from typer.testing import CliRunner

from proofline.cli import app, serve, tamper_demo_enabled

_RUNNER = CliRunner()


def test_serve_help_shows_the_local_defaults(monkeypatch) -> None:
    monkeypatch.setenv("COINGECKO_API_KEY", "test-key-not-real")
    result = _RUNNER.invoke(app, ["serve", "--help"])
    assert result.exit_code == 0
    assert "127.0.0.1" in result.stdout
    assert "8000" in result.stdout
    assert "test-key-not-real" not in result.stdout


def test_serve_does_not_load_settings() -> None:
    source = inspect.getsource(serve)
    assert "load_settings" not in source
    assert "dotenv" not in source
    assert "COINGECKO" not in source


def test_tamper_flag_is_only_the_string_true() -> None:
    assert tamper_demo_enabled({"PROOFLINE_ENABLE_TAMPER_DEMO": "true"}) is True
    assert tamper_demo_enabled({"PROOFLINE_ENABLE_TAMPER_DEMO": "True"}) is False
    assert tamper_demo_enabled({}) is False

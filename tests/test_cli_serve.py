"""``proofline serve`` help text. The command does not read the CoinGecko key."""

from __future__ import annotations

from typer.testing import CliRunner

from proofline.cli import app

_RUNNER = CliRunner()


def test_serve_help_shows_the_local_defaults(monkeypatch) -> None:
    monkeypatch.setenv("COINGECKO_API_KEY", "test-key-not-real")
    result = _RUNNER.invoke(app, ["serve", "--help"])
    assert result.exit_code == 0
    assert "127.0.0.1" in result.stdout
    assert "8000" in result.stdout
    assert "test-key-not-real" not in result.stdout

"""Replay report CLI. Does not load the CoinGecko key or write the judge bundle."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from proofline.cli import app
from proofline.paths import PROTECTED_BUNDLE, RECORDED_MINT

_RUNNER = CliRunner()
_ROOT = Path(__file__).resolve().parents[1]
_JUDGE = _ROOT / "examples" / "bundles" / PROTECTED_BUNDLE


def test_replay_report_writes_a_new_bundle(tmp_path: Path) -> None:
    before = _JUDGE.read_bytes()
    out = tmp_path / "replay.json"
    result = _RUNNER.invoke(
        app,
        ["report", "--mint", RECORDED_MINT, "--replay", "--out", out.as_posix()],
    )
    assert result.exit_code == 0, result.stdout
    assert out.is_file()
    document = json.loads(out.read_text(encoding="utf-8"))
    assert document["schema"] == "proofline.bundle/v1"
    assert document["bundle_id"] != "hand-built"
    assert document["report"]["subject"]["id"] == RECORDED_MINT
    assert _JUDGE.read_bytes() == before
    assert "COINGECKO" not in result.stdout


def test_replay_refuses_to_overwrite_the_judge_bundle(tmp_path: Path) -> None:
    before = _JUDGE.read_bytes()
    target = tmp_path / PROTECTED_BUNDLE
    result = _RUNNER.invoke(
        app,
        ["report", "--mint", RECORDED_MINT, "--replay", "--out", str(target)],
    )
    assert result.exit_code == 2
    assert "refusing to overwrite the judge bundle" in result.stdout
    assert not target.exists()
    assert _JUDGE.read_bytes() == before


def test_replay_plus_anchor_is_refused() -> None:
    before = _JUDGE.read_bytes()
    result = _RUNNER.invoke(
        app,
        ["report", "--mint", RECORDED_MINT, "--replay", "--anchor"],
    )
    assert result.exit_code == 2
    assert "replay does not send a Solana transaction" in result.stdout
    assert _JUDGE.read_bytes() == before

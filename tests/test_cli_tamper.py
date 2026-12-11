"""CLI tamper writes a copy. The judge bundle is not modified."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from proofline.cli import app
from proofline.paths import PROTECTED_BUNDLE

_RUNNER = CliRunner()
_ROOT = Path(__file__).resolve().parents[1]
_JUDGE = _ROOT / "examples" / "bundles" / PROTECTED_BUNDLE


def test_tamper_writes_out_and_leaves_the_source(tmp_path: Path) -> None:
    before = _JUDGE.read_bytes()
    out = tmp_path / "tampered.json"
    result = _RUNNER.invoke(
        app,
        ["tamper", _JUDGE.as_posix(), "--out", out.as_posix()],
    )
    assert result.exit_code == 0, result.stdout
    copied = json.loads(out.read_text(encoding="utf-8"))
    source = json.loads(before)
    assert copied["bundle_hash"] != source["bundle_hash"]
    assert copied["anchor"] == source["anchor"]
    assert _JUDGE.read_bytes() == before


def test_tamper_refuses_the_judge_filename(tmp_path: Path) -> None:
    before = _JUDGE.read_bytes()
    target = tmp_path / PROTECTED_BUNDLE
    result = _RUNNER.invoke(app, ["tamper", _JUDGE.as_posix(), "--out", str(target)])
    assert result.exit_code == 2
    assert "refusing to overwrite the judge bundle" in result.stdout
    assert not target.exists()
    assert _JUDGE.read_bytes() == before

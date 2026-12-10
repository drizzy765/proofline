"""Baseline returns model text and does not call the firewall."""

from __future__ import annotations

import inspect
from pathlib import Path

from proofline.agent import baseline
from proofline.agent.baseline import run_baseline

_NEEDLE = "999999.01"
_RECORDED = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "recorded"


def test_baseline_returns_the_sentence_and_skips_the_firewall(monkeypatch) -> None:
    called = False

    def _boom(*_args, **_kwargs):
        nonlocal called
        called = True
        raise AssertionError("firewall")

    monkeypatch.setattr("proofline.firewall.engine.check", _boom)
    sentence = f"The price is {_NEEDLE}"

    assert run_baseline(sentence) == sentence
    assert called is False
    assert "firewall" not in inspect.getsource(baseline)


def test_baseline_number_is_absent_from_the_recorded_fixtures() -> None:
    for path in _RECORDED.glob("*.json"):
        assert _NEEDLE not in path.read_text(encoding="utf-8")

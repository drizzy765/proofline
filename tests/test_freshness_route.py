"""Freshness panel is separate from VERIFIED and does not call CoinGecko."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from proofline.api.app import create_app
from proofline.api.report_page import VERIFIED_SENTENCE

_ROOT = Path(__file__).resolve().parents[1]
_BUNDLE = _ROOT / "examples" / "bundles" / "bonk-2026-12-05.json"


def test_freshness_is_not_verified_and_lists_not_checked() -> None:
    before = _BUNDLE.read_bytes()
    response = TestClient(create_app(_BUNDLE.parent)).post("/api/reports/hand-built/freshness")
    assert response.status_code == 200
    assert "not VERIFIED" in response.text
    assert "not_checked" in response.text
    assert "c1" in response.text
    assert VERIFIED_SENTENCE not in response.text
    assert _BUNDLE.read_bytes() == before

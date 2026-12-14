"""Download the saved bundle JSON. No CoinGecko call."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from proofline.api.app import create_app

_ROOT = Path(__file__).resolve().parents[1]
_BUNDLE = _ROOT / "examples" / "bundles" / "bonk-2026-12-05.json"


def test_download_bundle_matches_the_file() -> None:
    before = _BUNDLE.read_bytes()
    response = TestClient(create_app(_BUNDLE.parent)).get("/r/hand-built/bundle.json")
    assert response.status_code == 200
    payload = response.json()
    stored = json.loads(before)
    assert payload["bundle_id"] == stored["bundle_id"]
    assert payload["bundle_hash"] == stored["bundle_hash"]
    assert "attachment" in response.headers.get("content-disposition", "")
    assert _BUNDLE.read_bytes() == before


def test_missing_bundle_download_is_404(tmp_path) -> None:
    response = TestClient(create_app(tmp_path)).get("/r/missing/bundle.json")
    assert response.status_code == 404

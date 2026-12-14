"""A live memo with no anchor must not print a verify command it cannot resolve."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from proofline.api.app import create_app

_ROOT = Path(__file__).resolve().parents[1]
_BUNDLE = _ROOT / "examples" / "bundles" / "bonk-2026-12-05.json"


def _unanchored(tmp_path: Path) -> str:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    document.pop("anchor", None)
    document["bundle_id"] = "unanchored-live"
    document["report"]["report_id"] = "unanchored-live"
    (tmp_path / "unanchored-live.json").write_text(
        json.dumps(document), encoding="utf-8"
    )
    return "unanchored-live"


def test_unanchored_memo_html_hides_the_verify_block(tmp_path: Path) -> None:
    report_id = _unanchored(tmp_path)
    response = TestClient(create_app(tmp_path)).get(f"/r/{report_id}")
    assert response.status_code == 200
    text = response.text
    assert "UNANCHORED" in text
    assert "Anchoring runs on the CLI" in text
    assert "Live memos are not permanent" in text
    assert "not on chain" in text
    assert "proofline verify" not in text
    assert "Memo transaction:" not in text
    assert "bundle hash matches" not in text


def test_unanchored_json_hides_the_verify_command(tmp_path: Path) -> None:
    report_id = _unanchored(tmp_path)
    response = TestClient(create_app(tmp_path)).get(f"/api/reports/{report_id}")
    assert response.status_code == 200
    payload = response.json()
    assert payload["anchored"] is False
    assert payload["signature"] is None
    assert payload["verify_command"] == ""


def test_anchored_memo_keeps_the_verify_block() -> None:
    response = TestClient(create_app(_BUNDLE.parent)).get("/r/hand-built")
    assert response.status_code == 200
    assert "proofline verify examples/bundles/bonk-2026-12-05.json" in response.text
    assert "Memo transaction:" in response.text
    assert "bundle hash matches" in response.text

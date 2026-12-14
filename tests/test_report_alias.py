"""The /r/bonk-2026-12-05 alias serves the recorded Bonk memo."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from proofline.api.app import create_app

_BUNDLES = Path(__file__).resolve().parents[1] / "examples" / "bundles"


def test_alias_serves_same_bundle_as_hand_built() -> None:
    client = TestClient(create_app(_BUNDLES))
    old = client.get("/r/hand-built")
    new = client.get("/r/bonk-2026-12-05")
    assert old.status_code == 200
    assert new.status_code == 200
    assert new.text == old.text
    assert client.get("/api/reports/bonk-2026-12-05").json() == client.get("/api/reports/hand-built").json()
    assert client.get("/r/bonk-2026-12-05/bundle.json").content == (_BUNDLES / "bonk-2026-12-05.json").read_bytes()
    assert client.get("/r/missing").status_code == 404

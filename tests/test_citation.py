"""Copy-citation string names endpoint, field, as-of, bundle hash, and tx."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from proofline.api.app import create_app

_BUNDLES = Path(__file__).resolve().parents[1] / "examples" / "bundles"


def test_price_citation_has_endpoint_path_asof_hash_and_tx() -> None:
    client = TestClient(create_app(_BUNDLES))
    html = client.get("/r/hand-built/lines/price_usd")
    assert html.status_code == 200
    text = html.text
    assert "Copy citation" in text
    assert "onchain_token" in text
    assert "/data/attributes/price_usd" in text
    assert "as of" in text
    assert "bundle " in text
    assert "verified on Solana tx" in text
    json_body = client.get(
        "/api/reports/hand-built/lines/price_usd",
        headers={"Accept": "application/json"},
    ).json()
    citation = json_body["citation"]
    assert "Bonk" in citation
    assert "onchain_token" in citation
    assert "/data/attributes/price_usd" in citation
    assert "as of" in citation
    assert "bundle " in citation
    assert "verified on Solana tx" in citation
    assert json_body["kind"] == "receipt"

"""GET /proof and GET /api/proof. The page does not call Solana."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from proofline.api.app import create_app

_ROOT = Path(__file__).resolve().parents[1]
_BUNDLE = _ROOT / "examples" / "bundles" / "hand-built.json"
_FORBIDDEN = ("partner", "collaboration", "recommends", "endorsed")


def test_proof_page_lists_the_explorer_link_and_the_verify_command() -> None:
    before = _BUNDLE.read_bytes()
    document = json.loads(before)
    signature = document["anchor"]["signature"]
    client = TestClient(create_app(_BUNDLE.parent))
    response = client.get("/proof")
    assert response.status_code == 200
    assert f'href="https://explorer.solana.com/tx/{signature}"' in response.text
    assert "cluster=" not in response.text
    assert (
        "proofline verify examples/bundles/hand-built.json --cluster mainnet-beta" in response.text
    )
    assert 'href="https://www.coingecko.com/en/api/"' in response.text
    assert "Powered by Coingecko API" in response.text
    for word in _FORBIDDEN:
        assert word not in response.text.lower()
    for value in _excerpt_values(document):
        assert value not in response.text
    assert _BUNDLE.read_bytes() == before


def test_proof_json_signature_matches_the_bundle_file() -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    response = TestClient(create_app(_BUNDLE.parent)).get("/api/proof")
    assert response.status_code == 200
    payload = response.json()
    assert len(payload) >= 1
    row = next(item for item in payload if item["report_id"] == document["bundle_id"])
    assert row["signature"] == document["anchor"]["signature"]
    assert row["bundle_hash"] == document["bundle_hash"]
    assert row["cluster"] == "mainnet-beta"
    assert row["verify_command"] == (
        "proofline verify examples/bundles/hand-built.json --cluster mainnet-beta"
    )


def _excerpt_values(document: dict[str, object]) -> list[str]:
    values: list[str] = []
    receipts = document["receipts"]
    assert isinstance(receipts, list)
    for receipt in receipts:
        assert isinstance(receipt, dict)
        excerpts = receipt.get("excerpts") or []
        assert isinstance(excerpts, list)
        for excerpt in excerpts:
            assert isinstance(excerpt, dict)
            value = excerpt.get("value")
            if isinstance(value, str) and value != "":
                values.append(value)
    assert values
    return values

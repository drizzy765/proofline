"""Check chain now on /proof. Read-only. Does not edit the bundle."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from proofline.api.app import create_app
from proofline.solana.rpc import RpcError

_ROOT = Path(__file__).resolve().parents[1]
_BUNDLE = _ROOT / "examples" / "bundles" / "bonk-2026-12-05.json"
_TX = _ROOT / "tests" / "fixtures" / "solana" / "mainnet-memo-tx.json"


class _Replay:
    def __init__(self, result: object) -> None:
        self._result = result
        self.calls = 0

    def call(self, method: str, params: list[object]) -> object:
        self.calls += 1
        if method != "getTransaction":
            raise RpcError("rpc request failed")
        return self._result


class _Down:
    def call(self, method: str, params: list[object]) -> object:
        raise RpcError("rpc is unreachable")


def test_proof_page_has_check_chain_now() -> None:
    response = TestClient(create_app(_BUNDLE.parent)).get("/proof")
    assert response.status_code == 200
    assert "Check chain now" in response.text
    assert 'hx-post="/api/proof/verify"' in response.text
    assert 'href="/r/hand-built"' in response.text
    assert "> /proof<" in response.text or ">/proof<" in response.text


def test_check_chain_now_is_verified_against_the_saved_tx() -> None:
    before = _BUNDLE.read_bytes()
    tx = json.loads(_TX.read_text(encoding="utf-8"))
    replay = _Replay(tx["transaction"])
    client = TestClient(create_app(_BUNDLE.parent, rpc=replay))
    response = client.post("/api/proof/verify", json={"report_id": "hand-built"})
    assert response.status_code == 200
    assert "VERIFIED" in response.text
    assert "TAMPERED" not in response.text
    assert replay.calls == 1
    assert _BUNDLE.read_bytes() == before


def test_check_chain_rpc_error_is_unverified() -> None:
    client = TestClient(create_app(_BUNDLE.parent, rpc=_Down()))
    response = client.post("/api/proof/verify", json={"report_id": "hand-built"})
    assert response.status_code == 200
    assert "<p>UNVERIFIED</p>" in response.text
    assert "Could not reach Solana just now." in response.text
    assert "Retrying" not in response.text
    assert "TAMPERED" not in response.text

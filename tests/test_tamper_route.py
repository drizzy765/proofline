"""Tamper route. The flag-off path does not call the RPC."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from proofline.api.app import create_app
from proofline.api.report_page import VERIFIED_SENTENCE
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


def test_flag_off_has_no_button_and_does_not_call_the_rpc() -> None:
    replay = _Replay(None)
    client = TestClient(create_app(_BUNDLE.parent, rpc=replay, tamper_enabled=False))
    page = client.get("/r/hand-built")
    assert page.status_code == 200
    assert "Try it: change one digit" not in page.text
    assert "/api/demo/tamper" not in page.text
    response = client.post("/api/demo/tamper", json={"report_id": "hand-built"})
    assert response.status_code == 404
    assert response.text == "not found"
    assert replay.calls == 0


def test_flag_on_returns_tampered_at_v5_without_excerpt_values() -> None:
    before = _BUNDLE.read_bytes()
    document = json.loads(before)
    tx = json.loads(_TX.read_text(encoding="utf-8"))
    replay = _Replay(tx["transaction"])
    client = TestClient(create_app(_BUNDLE.parent, rpc=replay, tamper_enabled=True))
    page = client.get("/r/hand-built")
    assert 'hx-post="/api/demo/tamper"' in page.text
    assert "Try it: change one digit" in page.text
    assert 'id="tamper"' in page.text
    assert VERIFIED_SENTENCE in page.text
    assert "The file was edited after it was anchored." not in page.text
    assert 'p class="meta-line" style="max-width:78ch' in page.text
    response = client.post("/api/demo/tamper", json={"report_id": "hand-built"})
    assert response.status_code == 200
    assert "TAMPERED" in response.text
    assert "V5" in response.text
    assert "memo mismatch" in response.text
    assert "The file was edited after it was anchored." in response.text
    assert (
        "V5 fail — memo mismatch. The hash on Solana commits a different bundle." in response.text
    )
    assert (
        "TAMPERED means the bundle hash no longer matches the memo on Solana. "
        "None of the figures below are verified." in response.text
    )
    assert 'hx-swap-oob="outerHTML:.memo-head .stamp"' in response.text
    assert "hx-swap-oob='outerHTML:p.meta-line[style*=\"max-width:78ch\"]'" in response.text
    assert 'hx-swap-oob="delete:.foot .verdict-copy"' in response.text
    assert VERIFIED_SENTENCE not in response.text
    for value in _excerpt_values(document):
        assert value not in response.text
    assert _BUNDLE.read_bytes() == before
    assert client.get("/r/hand-built").text == page.text
    assert replay.calls == 1


def test_form_post_reaches_the_same_step() -> None:
    tx = json.loads(_TX.read_text(encoding="utf-8"))
    client = TestClient(
        create_app(_BUNDLE.parent, rpc=_Replay(tx["transaction"]), tamper_enabled=True)
    )
    response = client.post("/api/demo/tamper", data={"report_id": "hand-built"})
    assert response.status_code == 200
    assert "TAMPERED" in response.text
    assert "V5" in response.text


def test_rpc_error_stays_unverified() -> None:
    client = TestClient(create_app(_BUNDLE.parent, rpc=_Down(), tamper_enabled=True))
    response = client.post("/api/demo/tamper", json={"report_id": "hand-built"})
    assert response.status_code == 200
    assert "UNVERIFIED" in response.text
    assert "TAMPERED" not in response.text
    assert "The file was edited after it was anchored." not in response.text
    assert "hx-swap-oob" not in response.text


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
    return values

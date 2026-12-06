"""Replay the recorded mainnet transaction. The tamper test edits a copy."""

from __future__ import annotations

import json
from pathlib import Path

from proofline.bundle import bundle_hash
from proofline.solana.rpc import RpcError
from proofline.verifier.verify import verify

_ROOT = Path(__file__).resolve().parents[1]
_BUNDLE = _ROOT / "examples" / "bundles" / "hand-built.json"
_TX = _ROOT / "tests" / "fixtures" / "solana" / "mainnet-memo-tx.json"


class _Replay:
    def __init__(self, result: object) -> None:
        self._result = result

    def call(self, method: str, params: list[object]) -> object:
        if method != "getTransaction":
            raise RpcError("rpc request failed")
        return self._result


def test_examples_bundle_matches_the_recorded_mainnet_tx() -> None:
    found = sorted((_ROOT / "examples" / "bundles").glob("*.json"))
    assert [path.name for path in found] == ["hand-built.json"]
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    tx = json.loads(_TX.read_text(encoding="utf-8"))
    assert document["bundle_hash"] == tx["bundle_hash"]
    assert bundle_hash(document) == tx["bundle_hash"]
    assert document["anchor"]["signature"] == tx["signature"]
    assert document["anchor"]["signer"] == tx["signer"]
    assert document["anchor"]["slot"] == tx["slot"]
    assert document["anchor"]["block_time"] == tx["block_time"]
    assert document["anchor"]["cluster"] == "mainnet-beta"
    assert tx["fee_lamports"] == 5000


def test_replaying_the_saved_mainnet_transaction_is_verified() -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    tx = json.loads(_TX.read_text(encoding="utf-8"))
    result = verify(document, _Replay(tx["transaction"]), allowed_signers={tx["signer"]})
    assert result.status == "VERIFIED"


def test_one_digit_copy_is_tampered_and_the_mainnet_file_is_unchanged() -> None:
    before = _BUNDLE.read_bytes()
    document = json.loads(before)
    tx = json.loads(_TX.read_text(encoding="utf-8"))
    _bump_excerpt(document)
    result = verify(document, _Replay(tx["transaction"]), allowed_signers={tx["signer"]})
    assert result.status == "TAMPERED"
    assert _BUNDLE.read_bytes() == before


def _bump_excerpt(document: dict) -> None:
    for receipt in document["receipts"]:
        for excerpt in receipt.get("excerpts") or []:
            value = excerpt.get("value")
            if isinstance(value, str) and any(char.isdigit() for char in value):
                chars = list(value)
                for index in range(len(chars) - 1, -1, -1):
                    if chars[index].isdigit():
                        chars[index] = "0" if chars[index] != "0" else "1"
                        excerpt["value"] = "".join(chars)
                        return
    raise AssertionError("no numeric excerpt")

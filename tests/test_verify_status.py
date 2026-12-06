"""V5 and the VERIFIED rule. The RPC is in memory."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from proofline.bundle import anchor_from_recorded_tx, attach_anchor
from proofline.solana.memo import MEMO_PROGRAM_ID
from proofline.solana.readback import fetch_memo
from proofline.solana.rpc import RpcError
from proofline.verifier.anchor_status import classify_readback
from proofline.verifier.verify import verify

_ROOT = Path(__file__).resolve().parents[1]
_BUNDLE = _ROOT / "tests" / "fixtures" / "solana" / "devnet-bundle.json"
_TX = _ROOT / "tests" / "fixtures" / "solana" / "devnet-memo-tx.json"


class _Rpc:
    def __init__(self, result: object) -> None:
        self._result = result

    def call(self, method: str, params: list[object]) -> object:
        if isinstance(self._result, Exception):
            raise self._result
        if method != "getTransaction":
            raise RpcError("rpc request failed")
        return self._result


def test_fake_finalized_memo_is_verified() -> None:
    document, tx = _anchored()
    result = verify(document, _Rpc(tx["transaction"]), allowed_signers={tx["signer"]})
    assert result.status == "VERIFIED"
    assert [step.status for step in result.steps] == ["ok", "ok", "ok", "ok", "ok"]
    assert result.freshness
    assert {item.status for item in result.freshness} == {"not_checked"}


def test_rpc_failure_is_unverified() -> None:
    document, tx = _anchored()
    result = verify(
        document,
        _Rpc(RpcError("rpc is unreachable")),
        allowed_signers={tx["signer"]},
    )
    assert result.status == "UNVERIFIED"
    assert result.status != "VERIFIED"


def test_memo_text_mismatch_is_tampered() -> None:
    document, tx = _anchored()
    raw = copy.deepcopy(tx["transaction"])
    _flip_memo(raw)
    result = verify(document, _Rpc(raw), allowed_signers={tx["signer"]})
    assert result.status == "TAMPERED"


def test_signer_outside_the_allowed_list_is_tampered() -> None:
    document, tx = _anchored()
    result = verify(document, _Rpc(tx["transaction"]), allowed_signers={"not-the-anchor-signer"})
    assert result.status == "TAMPERED"


def test_offline_anchored_bundle_is_unverified() -> None:
    document, tx = _anchored()
    result = verify(document, offline=True, allowed_signers={tx["signer"]})
    assert result.status == "UNVERIFIED"


def test_clean_bundle_without_an_anchor_is_unanchored() -> None:
    document, tx = _anchored()
    bare = {key: value for key, value in document.items() if key != "anchor"}
    result = verify(bare, _Rpc(tx["transaction"]), allowed_signers={tx["signer"]})
    assert result.status == "UNANCHORED"


def test_classify_readback_match_is_ok_and_not_verified() -> None:
    _document, tx = _anchored()
    fetched = fetch_memo(tx["signature"], _Rpc(tx["transaction"]))
    status = classify_readback(tx["memo"], tx["signer"], {tx["signer"]}, lambda: fetched)
    assert status == "ok"
    assert status != "VERIFIED"
    assert fetched.signer == tx["signer"]


def _anchored() -> tuple[dict, dict]:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    tx = json.loads(_TX.read_text(encoding="utf-8"))
    if "anchor" not in document:
        document = attach_anchor(document, anchor_from_recorded_tx(tx))
    return document, tx


def _flip_memo(raw: dict) -> None:
    instructions = raw["transaction"]["message"]["instructions"]
    for instruction in instructions:
        parsed = instruction.get("parsed")
        program = instruction.get("programId")
        if program == MEMO_PROGRAM_ID and isinstance(parsed, str) and parsed:
            instruction["parsed"] = parsed[:-1] + ("0" if parsed[-1] != "0" else "1")
            return
    raise AssertionError("memo instruction is missing")

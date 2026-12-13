"""Offline read-back cases. No network and no key material."""

from __future__ import annotations

import httpx

from proofline.solana.memo import MEMO_PROGRAM_ID
from proofline.solana.readback import FetchedMemo, MemoNotFound, fetch_memo
from proofline.solana.rpc import HttpxRpc, RpcError
from proofline.verifier.anchor_status import classify_readback

_SIGNER = "Signer111111111111111111111111111111111111"
_OTHER = "Other1111111111111111111111111111111111111"
_MEMO = "proofline:v1:" + ("ab" * 32)


class _Rpc:
    def __init__(self, result: object) -> None:
        self._result = result

    def call(self, method: str, params: list[object]) -> object:
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def _tx(
    memo: str = _MEMO,
    signer: str = _SIGNER,
    *,
    instructions: list[object] | None = None,
) -> dict:
    if instructions is None:
        instructions = [{"program": "spl-memo", "programId": MEMO_PROGRAM_ID, "parsed": memo}]
    return {
        "slot": 10,
        "blockTime": 1_700_000_000,
        "meta": {"err": None, "fee": 5000},
        "transaction": {
            "message": {
                "accountKeys": [{"pubkey": signer, "signer": True}],
                "instructions": instructions,
            }
        },
    }


def test_matching_memo_is_ok_and_not_verified() -> None:
    fetched = fetch_memo("sig", _Rpc(_tx()))
    status = classify_readback(_MEMO, _SIGNER, {_SIGNER}, lambda: fetched)
    assert status == "ok"
    assert status != "VERIFIED"
    assert fetched.fee_lamports == 5000
    assert fetched.signer == _SIGNER


def test_memo_text_mismatch_is_tampered() -> None:
    fetched = fetch_memo("sig", _Rpc(_tx()))
    status = classify_readback(_MEMO[:-1] + "c", _SIGNER, {_SIGNER}, lambda: fetched)
    assert status == "TAMPERED"


def test_missing_transaction_is_missing() -> None:
    def fetch() -> FetchedMemo:
        fetch_memo("sig", _Rpc(None))
        raise AssertionError("missing transaction returned a memo")

    assert classify_readback(_MEMO, _SIGNER, {_SIGNER}, fetch) == "MISSING"


def test_transaction_without_a_memo_is_missing() -> None:
    payload = _tx(
        instructions=[
            {"programId": "11111111111111111111111111111111", "parsed": "nope"},
        ]
    )

    def fetch() -> FetchedMemo:
        return fetch_memo("sig", _Rpc(payload))

    try:
        fetch()
    except MemoNotFound as exc:
        assert "memo" in str(exc)
    else:
        raise AssertionError("a memo was accepted")
    assert classify_readback(_MEMO, _SIGNER, {_SIGNER}, fetch) == "MISSING"


def test_wrong_signer_is_rejected() -> None:
    fetched = fetch_memo("sig", _Rpc(_tx(signer=_OTHER)))
    assert classify_readback(_MEMO, _SIGNER, {_SIGNER}, lambda: fetched) == "WRONG_SIGNER"


def test_signer_outside_the_allowed_list_is_rejected() -> None:
    fetched = fetch_memo("sig", _Rpc(_tx()))
    assert classify_readback(_MEMO, _SIGNER, set(), lambda: fetched) == "WRONG_SIGNER"


def test_rpc_down_is_unverified() -> None:
    def fetch() -> FetchedMemo:
        raise RpcError("rpc is unreachable")

    assert classify_readback(_MEMO, _SIGNER, {_SIGNER}, fetch) == "UNVERIFIED"


def test_httpx_rpc_retries_a_response_with_no_memo_text() -> None:
    good = _tx()
    bad = _tx(
        instructions=[
            {"programId": "11111111111111111111111111111111", "parsed": "nope"},
        ]
    )
    seen = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["n"] += 1
        body = bad if seen["n"] < 2 else good
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": body})

    rpc = HttpxRpc(
        "https://api.devnet.solana.com",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
        attempts=3,
        backoff_s=(0.0, 0.0, 0.0),
        sleeper=lambda _s: None,
    )
    fetched = fetch_memo("sig", rpc)
    assert fetched.memo == _MEMO
    assert seen["n"] == 2
    assert fetched.endpoint == "devnet (public)"

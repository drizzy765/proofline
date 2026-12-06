"""Offline memo construction. The keypair is generated in the test."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest
from solders.keypair import Keypair
from solders.transaction import Transaction

from proofline.solana.anchor import AnchorError, anchor
from proofline.solana.keys import KeyLoadError, load_keypair, public_key
from proofline.solana.memo import MEMO_PROGRAM_ID, MemoError, memo_text, signed_memo_transaction
from proofline.solana.rpc import RpcError

_HASH = "ab" * 32


class _Rpc:
    def __init__(self, responses: list[object]) -> None:
        self._responses = list(responses)

    def call(self, method: str, params: list[object]) -> object:
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def test_memo_text_rejects_a_short_hash() -> None:
    with pytest.raises(MemoError):
        memo_text("abc")


def test_signed_transaction_contains_the_memo_text() -> None:
    keypair = Keypair()
    blockhash = "11111111111111111111111111111111"
    encoded = signed_memo_transaction(keypair, memo_text(_HASH), blockhash)
    transaction = Transaction.from_bytes(base64.b64decode(encoded))
    instruction = transaction.message.instructions[0]
    program = transaction.message.account_keys[instruction.program_id_index]
    assert str(program) == MEMO_PROGRAM_ID
    assert bytes(instruction.data) == memo_text(_HASH).encode("utf-8")


def test_anchor_refuses_a_hash_the_firewall_did_not_pass() -> None:
    with pytest.raises(AnchorError, match="firewall"):
        anchor(
            _HASH,
            firewall_ok=False,
            keypair=Keypair(),
            rpc=_Rpc([]),
            cluster="devnet",
        )


def test_anchor_returns_the_rpc_signature() -> None:
    keypair = Keypair()
    rpc = _Rpc([{"value": {"blockhash": "11111111111111111111111111111111"}}, "sig-from-rpc"])
    sent = anchor(_HASH, firewall_ok=True, keypair=keypair, rpc=rpc, cluster="devnet")
    assert sent.signature == "sig-from-rpc"
    assert sent.signer == public_key(keypair)
    assert sent.memo == memo_text(_HASH)


def test_anchor_rpc_failure_has_no_signature() -> None:
    rpc = _Rpc([RpcError("rpc is unreachable")])
    with pytest.raises(AnchorError, match="not built"):
        anchor(_HASH, firewall_ok=True, keypair=Keypair(), rpc=rpc, cluster="devnet")


def test_load_keypair_round_trip(tmp_path: Path) -> None:
    keypair = Keypair()
    path = tmp_path / "anchor.json"
    path.write_text(json.dumps(list(bytes(keypair))), encoding="utf-8")
    loaded = load_keypair(path)
    assert public_key(loaded) == public_key(keypair)


def test_load_keypair_rejects_a_short_file(tmp_path: Path) -> None:
    path = tmp_path / "anchor.json"
    path.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(KeyLoadError):
        load_keypair(path)

"""Read a Memo at finalized commitment.

The bundle's anchor fields are not evidence. Slot, signer, and memo text come
from ``getTransaction``. A transport failure raises ``RpcError``. A null
result or a transaction with no memo raises ``MemoNotFound``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace

from proofline.solana.memo import MEMO_PROGRAM_ID
from proofline.solana.rpc import HttpxRpc, Rpc, safe_endpoint

_LOG = logging.getLogger("proofline.readback")


class MemoNotFound(Exception):
    """The finalized transaction has no memo to compare."""


@dataclass(frozen=True)
class FetchedMemo:
    """What the chain returned for one signature."""

    memo: str
    signer: str
    slot: int
    block_time: int | None
    fee_lamports: int | None
    endpoint: str | None = None


def read_memo(signature: str, rpc: Rpc) -> str:
    """Return the memo text. See ``fetch_memo`` for the signer and the slot."""
    return fetch_memo(signature, rpc).memo


def fetch_memo(signature: str, rpc: Rpc) -> FetchedMemo:
    """Fetch the transaction at ``finalized`` and parse the memo instruction.

    On ``HttpxRpc``, a missing memo text is retryable and runs the full
    endpoint ladder before ``MemoNotFound`` is raised.
    """
    params: list[object] = [
        signature,
        {
            "encoding": "jsonParsed",
            "commitment": "finalized",
            "maxSupportedTransactionVersion": 0,
        },
    ]
    if isinstance(rpc, HttpxRpc):
        result = rpc.call("getTransaction", params, retry_if=_missing_memo)
    else:
        result = rpc.call("getTransaction", params)
    if result is None:
        raise MemoNotFound("transaction is not on chain")
    if not isinstance(result, dict):
        raise MemoNotFound("transaction result was not an object")
    fetched = _parse_transaction(result)
    endpoint = getattr(rpc, "last_endpoint", None)
    if isinstance(endpoint, str) and endpoint != "":
        fetched = replace(fetched, endpoint=safe_endpoint(endpoint))
    _LOG.info("readback ok endpoint=%s slot=%s", fetched.endpoint, fetched.slot)
    return fetched


def _missing_memo(result: object) -> bool:
    """True when the RPC body is absent or has no memo instruction to compare."""
    if result is None:
        return True
    if not isinstance(result, dict):
        return True
    try:
        _parse_transaction(result)
    except MemoNotFound:
        return True
    return False


def _parse_transaction(result: dict[str, object]) -> FetchedMemo:
    meta = result.get("meta")
    if not isinstance(meta, dict):
        raise MemoNotFound("transaction has no meta")
    if meta.get("err") is not None:
        raise MemoNotFound("transaction failed on chain")
    transaction = result.get("transaction")
    if not isinstance(transaction, dict):
        raise MemoNotFound("transaction body is missing")
    message = transaction.get("message")
    if not isinstance(message, dict):
        raise MemoNotFound("transaction message is missing")
    signer = _fee_payer(message.get("accountKeys"))
    memo = _memo_text(message.get("instructions"))
    slot = result.get("slot")
    if isinstance(slot, bool) or not isinstance(slot, int):
        raise MemoNotFound("transaction slot is missing")
    block_time = result.get("blockTime")
    if block_time is not None and (isinstance(block_time, bool) or not isinstance(block_time, int)):
        raise MemoNotFound("transaction time is not an integer")
    fee = meta.get("fee")
    if fee is not None and (isinstance(fee, bool) or not isinstance(fee, int)):
        fee = None
    return FetchedMemo(
        memo=memo,
        signer=signer,
        slot=slot,
        block_time=block_time if isinstance(block_time, int) else None,
        fee_lamports=fee if isinstance(fee, int) else None,
    )


def _fee_payer(account_keys: object) -> str:
    if not isinstance(account_keys, list) or not account_keys:
        raise MemoNotFound("transaction has no fee payer")
    first = account_keys[0]
    if isinstance(first, str) and first != "":
        return first
    if isinstance(first, dict):
        pubkey = first.get("pubkey")
        if isinstance(pubkey, str) and pubkey != "":
            return pubkey
    raise MemoNotFound("transaction has no fee payer")


def _memo_text(instructions: object) -> str:
    if not isinstance(instructions, list):
        raise MemoNotFound("memo instruction is missing")
    for instruction in instructions:
        if not isinstance(instruction, dict):
            continue
        program_id = instruction.get("programId")
        program = instruction.get("program")
        if program_id != MEMO_PROGRAM_ID and program != "spl-memo":
            continue
        parsed = instruction.get("parsed")
        if isinstance(parsed, str) and parsed != "":
            return parsed
    raise MemoNotFound("memo instruction is missing")

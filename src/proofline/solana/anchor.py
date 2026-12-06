"""Send a Memo transaction for a bundle hash that passed the firewall.

``anchor`` refuses to run unless the caller passes ``firewall_ok=True``.
The signature is whatever the RPC returns. Slot and memo text are read back
separately at finalized commitment.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Literal

from solders.keypair import Keypair

from proofline.solana.keys import public_key
from proofline.solana.memo import MemoError, memo_text, signed_memo_transaction
from proofline.solana.readback import FetchedMemo, MemoNotFound, fetch_memo
from proofline.solana.rpc import Rpc, RpcError

Cluster = Literal["devnet", "mainnet-beta"]
DEVNET_RPC = "https://api.devnet.solana.com"
MAINNET_RPC = "https://api.mainnet-beta.solana.com"


class AnchorError(Exception):
    """The memo transaction was not sent."""


@dataclass(frozen=True)
class SentAnchor:
    """A submitted memo. ``slot`` is filled only after a finalized read-back."""

    signature: str
    signer: str
    cluster: Cluster
    memo: str


def anchor(
    bundle_hash: str,
    *,
    firewall_ok: bool,
    keypair: Keypair,
    rpc: Rpc,
    cluster: Cluster,
) -> SentAnchor:
    """Send ``proofline:v1:<bundle_hash>`` as one memo instruction.

    Raises ``AnchorError`` when the firewall did not pass, the hash is not
    64 hex characters, or the RPC rejects the transaction.
    """
    if firewall_ok is not True:
        raise AnchorError("refusing to anchor a hash that did not pass the firewall")
    try:
        text = memo_text(bundle_hash)
        blockhash = _blockhash(rpc)
        encoded = signed_memo_transaction(keypair, text, blockhash)
    except (MemoError, RpcError, ValueError) as exc:
        raise AnchorError("memo transaction was not built") from exc
    try:
        signature = rpc.call(
            "sendTransaction",
            [encoded, {"encoding": "base64", "preflightCommitment": "confirmed"}],
        )
    except RpcError as exc:
        raise AnchorError("rpc rejected the memo transaction") from exc
    if not isinstance(signature, str) or signature == "":
        raise AnchorError("rpc returned no signature")
    return SentAnchor(
        signature=signature,
        signer=public_key(keypair),
        cluster=cluster,
        memo=text,
    )


def wait_for_memo(
    signature: str,
    rpc: Rpc,
    *,
    attempts: int = 15,
    pause_s: float = 2.0,
    sleeper=time.sleep,
) -> FetchedMemo:
    """Poll ``getTransaction`` until the memo is finalized or attempts run out."""
    last: MemoNotFound | None = None
    for attempt in range(attempts):
        try:
            return fetch_memo(signature, rpc)
        except MemoNotFound as exc:
            last = exc
            if attempt + 1 < attempts:
                sleeper(pause_s)
        except RpcError:
            if attempt + 1 == attempts:
                raise
            sleeper(pause_s)
    assert last is not None
    raise last


def _blockhash(rpc: Rpc) -> str:
    result = rpc.call("getLatestBlockhash", [{"commitment": "confirmed"}])
    if not isinstance(result, dict):
        raise RpcError("blockhash response was not an object")
    value = result.get("value")
    if not isinstance(value, dict):
        raise RpcError("blockhash response was not an object")
    blockhash = value.get("blockhash")
    if not isinstance(blockhash, str) or blockhash == "":
        raise RpcError("blockhash is missing")
    return blockhash

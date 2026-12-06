"""Memo program text and the transaction that carries it.

Program id confirmed from the SPL Memo docs and the Explorer account page:
``MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr``.
https://spl.solana.com/memo
"""

from __future__ import annotations

import base64
import re

from solders.hash import Hash
from solders.instruction import Instruction
from solders.keypair import Keypair
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction

MEMO_PROGRAM_ID = "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr"
MEMO_PREFIX = "proofline:v1:"
_HASH = re.compile(r"^[0-9a-f]{64}$")
_MEMO_PUBKEY = Pubkey.from_string(MEMO_PROGRAM_ID)


class MemoError(Exception):
    """The memo text or the transaction could not be built."""


def memo_text(bundle_hash: str) -> str:
    """Return ``proofline:v1:<64 hex>``. Any other hash is rejected."""
    if _HASH.fullmatch(bundle_hash) is None:
        raise MemoError("bundle hash is not 64 hex characters")
    return f"{MEMO_PREFIX}{bundle_hash}"


def signed_memo_transaction(keypair: Keypair, text: str, blockhash: str) -> str:
    """Return a base64 legacy transaction with one unsigned-account memo instruction."""
    instruction = Instruction(_MEMO_PUBKEY, text.encode("utf-8"), [])
    message = Message.new_with_blockhash(
        [instruction],
        keypair.pubkey(),
        Hash.from_string(blockhash),
    )
    transaction = Transaction.new_unsigned(message)
    transaction.sign([keypair], transaction.message.recent_blockhash)
    return base64.b64encode(bytes(transaction)).decode("ascii")

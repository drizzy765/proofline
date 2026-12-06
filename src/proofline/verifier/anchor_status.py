"""Map one finalized memo read to a status.

``ok`` means the memo text and the fee payer match. It is not ``VERIFIED``.
``VERIFIED`` still requires the schema, the bundle hash, the receipt chain,
and the firewall, then this read-back, on the same run.
"""

from __future__ import annotations

from collections.abc import Callable
from collections.abc import Set as AbstractSet

from proofline.solana.readback import FetchedMemo, MemoNotFound
from proofline.solana.rpc import RpcError


def classify_readback(
    expected_memo: str,
    expected_signer: str,
    allowed_signers: AbstractSet[str],
    fetch: Callable[[], FetchedMemo],
) -> str:
    """Return ``ok``, ``TAMPERED``, ``MISSING``, ``WRONG_SIGNER``, or ``UNVERIFIED``."""
    try:
        fetched = fetch()
    except RpcError:
        return "UNVERIFIED"
    except MemoNotFound:
        return "MISSING"
    if fetched.signer != expected_signer or fetched.signer not in allowed_signers:
        return "WRONG_SIGNER"
    if fetched.memo != expected_memo:
        return "TAMPERED"
    return "ok"

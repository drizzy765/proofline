"""Shared, surface-safe strings for the on-chain read-back.

The CLI and both UIs render these exact sentences. Nothing here is developer
speak ("rpc is unreachable", "memo was not read back") and nothing here claims
VERIFIED.
"""

from __future__ import annotations

from proofline.timestamps import format_block_time, format_utc

COULD_NOT_REACH = "Could not reach Solana just now."
ABSENT_RETRY = "The RPC did not return the memo. Retrying…"
STALE_STATUS = "UNVERIFIED_STALE"

__all__ = [
    "ABSENT_RETRY",
    "COULD_NOT_REACH",
    "STALE_STATUS",
    "format_block_time",
    "format_utc",
    "stale_sentence",
]


def stale_sentence(read_at: str) -> str:
    """The final sentence when a cached read exists but every endpoint failed."""
    return f"Could not reach Solana just now. This bundle matched the memo we read at {read_at}."

"""Shared, surface-safe strings for the on-chain read-back.

The CLI and both UIs render these exact sentences. Nothing here is developer
speak ("rpc is unreachable", "memo was not read back") and nothing here claims
VERIFIED.
"""

from __future__ import annotations

from datetime import datetime

COULD_NOT_REACH = "Could not reach Solana just now. Retrying…"
ABSENT_RETRY = "The RPC did not return the memo. Retrying…"
STALE_STATUS = "UNVERIFIED_STALE"


def stale_sentence(read_at: str) -> str:
    """The final sentence when a cached read exists but every endpoint failed."""
    return f"Could not reach Solana just now. This bundle matched the memo we read at {read_at}."


def format_utc(value: datetime) -> str:
    """Format a UTC time as ``12 Dec 2026, 14:02 UTC`` (no platform strftime flags)."""
    return f"{value.day} {value.strftime('%b %Y, %H:%M')} UTC"

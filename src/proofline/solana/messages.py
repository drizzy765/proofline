"""Shared, surface-safe strings for the on-chain read-back.

The CLI and both UIs render these exact sentences. Nothing here is developer
speak ("rpc is unreachable", "memo was not read back") and nothing here claims
VERIFIED.
"""

from __future__ import annotations

from datetime import UTC, datetime

COULD_NOT_REACH = "Could not reach Solana just now. Retrying…"
ABSENT_RETRY = "The RPC did not return the memo. Retrying…"
STALE_STATUS = "UNVERIFIED_STALE"


def stale_sentence(read_at: str) -> str:
    """The final sentence when a cached read exists but every endpoint failed."""
    return f"Could not reach Solana just now. This bundle matched the memo we read at {read_at}."


def format_utc(value: datetime) -> str:
    """Format a UTC time as ``12 Dec 2026, 14:02 UTC`` (no platform strftime flags)."""
    return f"{value.day} {value.strftime('%b %Y, %H:%M')} UTC"


def _relative(seconds: int) -> str:
    if seconds < 60:
        return "just now"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
    hours = minutes // 60
    if hours < 24:
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    days = hours // 24
    if days < 14:
        return f"{days} day{'s' if days != 1 else ''} ago"
    weeks = days // 7
    return f"{weeks} week{'s' if weeks != 1 else ''} ago"


def format_block_time(epoch: int, now: datetime | None = None) -> str:
    """Format a Unix block time as ``6 Dec 2026, 14:31 UTC (6 days ago)``."""
    value = datetime.fromtimestamp(epoch, UTC)
    base = format_utc(value)
    reference = now if now is not None else datetime.now(UTC)
    seconds = int((reference - value).total_seconds())
    if seconds < 0:
        return base
    return f"{base} ({_relative(seconds)})"

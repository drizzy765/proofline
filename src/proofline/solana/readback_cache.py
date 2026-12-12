"""Last successful read-back per bundle, kept in memory for the process.

Render runs one FastAPI process, so this survives between requests in a session.
It is not written to disk: a restart loses it, and a lost cache is honest (no
stale read is invented). A cached read is never reported as VERIFIED.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CachedRead:
    """One successful on-chain read, with the UTC time it happened."""

    signature: str | None
    slot: int | None
    block_time: int | None
    commitment: str
    endpoint: str | None
    read_at: str


_CACHE: dict[str, CachedRead] = {}


def remember(signature: str, read: CachedRead) -> None:
    """Store the latest successful read for ``signature``."""
    _CACHE[signature] = read


def recall(signature: str) -> CachedRead | None:
    """Return the last successful read for ``signature``, or None."""
    return _CACHE.get(signature)


def clear() -> None:
    """Drop the cache. Tests use this between cases."""
    _CACHE.clear()

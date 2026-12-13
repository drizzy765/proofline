"""Last successful read-back per bundle, kept in memory for the process.

Render runs one FastAPI process, so this survives between requests in a session.
It is not written to disk: a restart loses it, and a lost cache is honest (no
stale read is invented). Without ``cache_ttl_s`` a cached read is never reported
as VERIFIED; it only backs a labelled stale result after a failed re-read.
"""

from __future__ import annotations

import time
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
    memo: str | None = None
    signer: str | None = None
    read_epoch: float | None = None


_CACHE: dict[str, CachedRead] = {}


def remember(signature: str, read: CachedRead) -> None:
    """Store the latest successful read for ``signature``."""
    _CACHE[signature] = read


def recall(signature: str) -> CachedRead | None:
    """Return the last successful read for ``signature``, or None."""
    return _CACHE.get(signature)


def recall_fresh(
    signature: str, ttl_s: float, *, now: float | None = None
) -> CachedRead | None:
    """A cached read younger than ``ttl_s``, or None. Never for an old read."""
    cached = recall(signature)
    if cached is None or cached.read_epoch is None:
        return None
    current = time.time() if now is None else now
    if current - cached.read_epoch > ttl_s:
        return None
    return cached


def clear() -> None:
    """Drop the cache. Tests use this between cases."""
    _CACHE.clear()

"""Per-client limiter. Returns the wait when tripped, never a bare bool."""

from __future__ import annotations


class IpRateLimit:
    """Allow ``max_events`` hits inside ``window_s`` seconds for one key."""

    def __init__(self, max_events: int = 5, window_s: float = 3600) -> None:
        self._max = max_events
        self._window = window_s
        self._hits: dict[str, list[float]] = {}

    def allow(self, key: str, now: float) -> float | None:
        """Return ``None`` and record the hit, or the seconds until a slot frees."""
        recent = [stamp for stamp in self._hits.get(key, []) if now - stamp < self._window]
        if len(recent) >= self._max:
            self._hits[key] = recent
            oldest = recent[0]
            return max(0.0, self._window - (now - oldest))
        recent.append(now)
        self._hits[key] = recent
        return None

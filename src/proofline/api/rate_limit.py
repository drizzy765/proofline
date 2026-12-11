"""Per-IP live-run limiter. No secrets."""

from __future__ import annotations


class IpRateLimit:
    """Allow ``max_events`` hits inside ``window_s`` seconds per IP."""

    def __init__(self, max_events: int = 5, window_s: float = 3600) -> None:
        self._max = max_events
        self._window = window_s
        self._hits: dict[str, list[float]] = {}

    def allow(self, ip: str, now: float) -> bool:
        """Return True and record the hit, or False when the window is full."""
        recent = [stamp for stamp in self._hits.get(ip, []) if now - stamp < self._window]
        if len(recent) >= self._max:
            self._hits[ip] = recent
            return False
        recent.append(now)
        self._hits[ip] = recent
        return True

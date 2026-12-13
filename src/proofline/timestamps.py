"""Human-facing timestamps: absolute UTC plus a relative age.

Raw ISO belongs in a ``<time datetime>`` attribute or a copyable raw field.
"""

from __future__ import annotations

from datetime import UTC, datetime

_MONTHS = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


def parse_iso(text: str) -> datetime | None:
    """Parse an ISO-8601 stamp. ``Z`` and naive values are treated as UTC."""
    raw = text.strip()
    if raw == "":
        return None
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        value = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def iso_utc(value: datetime) -> str:
    """Canonical ``YYYY-MM-DDTHH:MM:SSZ`` form for datetime attributes."""
    return value.astimezone(UTC).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def format_utc(value: datetime) -> str:
    """Format a UTC time as ``12 Dec 2026, 14:02 UTC`` (English month names)."""
    utc = value.astimezone(UTC)
    month = _MONTHS[utc.month - 1]
    return f"{utc.day} {month} {utc.year}, {utc:%H:%M} UTC"


def relative_age(seconds: int) -> str:
    """Elapsed-time label used next to the absolute stamp."""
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


def format_stamp(value: datetime, now: datetime | None = None) -> str:
    """Absolute UTC plus relative age: ``5 Dec 2026, 13:24 UTC (8 days ago)``."""
    utc = value.astimezone(UTC).replace(microsecond=0)
    base = format_utc(utc)
    reference = (now if now is not None else datetime.now(UTC)).astimezone(UTC)
    seconds = int((reference - utc).total_seconds())
    if seconds < 0:
        return base
    return f"{base} ({relative_age(seconds)})"


def format_iso_stamp(text: str, now: datetime | None = None) -> str:
    """``format_stamp`` for an ISO string. Empty when the stamp cannot be parsed."""
    parsed = parse_iso(text)
    if parsed is None:
        return ""
    return format_stamp(parsed, now)


def format_block_time(epoch: int, now: datetime | None = None) -> str:
    """Format a Unix block time as ``6 Dec 2026, 14:31 UTC (6 days ago)``."""
    return format_stamp(datetime.fromtimestamp(epoch, UTC), now)


def iso_from_epoch(epoch: int) -> str:
    """ISO-Z form of a Unix block time, for ``<time datetime>``."""
    return iso_utc(datetime.fromtimestamp(epoch, UTC))

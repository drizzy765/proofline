"""The recorded FW-14 demo pair, read from the committed logs.

Render and Vercel both show the same artifact through ``/api/blocks``. The
baseline numbers are the plain LLM's own output; they are highlighted as unbound
figures, never presented as claims.
"""

from __future__ import annotations

import html
import json
import re
from typing import Any

from proofline.paths import ROOT
from proofline.timestamps import format_iso_stamp

_BASELINE = ROOT / "logs" / "demo" / "baseline.jsonl"
_PROOFLINE = ROOT / "logs" / "demo" / "proofline.jsonl"
_REPO = "https://github.com/drizzy765/proofline/blob/main"

_NUMBER = re.compile(
    r"\$\d[\d,]*(?:\.\d+)?"
    r"|\d[\d,]*(?:\.\d+)?\s?(?:billion|million|thousand|trillion|bn|[KMBT])\b"
    r"|\d[\d,]*(?:\.\d+)?%"
    r"|\d{1,3}(?:,\d{3})+(?:\.\d+)?"
    r"|\d+\.\d{4,}"
)
_YEAR = re.compile(r"^(?:19|20)\d{2}$")


def load_artifacts() -> dict[str, Any] | None:
    """Return the baseline text and the recorded BLOCK payload, or None."""
    try:
        baseline_line = _BASELINE.read_text(encoding="utf-8").splitlines()[0]
        blocked_line = _PROOFLINE.read_text(encoding="utf-8").splitlines()[0]
        baseline = json.loads(baseline_line)
        blocked = json.loads(blocked_line)
    except (OSError, UnicodeError, json.JSONDecodeError, IndexError):
        return None
    if not isinstance(baseline, dict) or not isinstance(blocked, dict):
        return None
    return {
        "baseline": {
            "model": baseline.get("model"),
            "started_at": baseline.get("started_at"),
            "started_at_text": _stamp_text(baseline.get("started_at")),
            "text": baseline.get("text", ""),
        },
        "blocked": {
            "rule": blocked.get("rule"),
            "attempts": blocked.get("attempts"),
            "model": blocked.get("model"),
            "outcome": blocked.get("outcome"),
            "started_at": blocked.get("started_at"),
            "started_at_text": _stamp_text(blocked.get("started_at")),
        },
        "raw": {"baseline": baseline_line, "blocked": blocked_line},
        "links": {
            "baseline": f"{_REPO}/logs/demo/baseline.jsonl",
            "blocked": f"{_REPO}/logs/demo/proofline.jsonl",
        },
    }


def _stamp_text(value: object) -> str:
    if not isinstance(value, str) or value == "":
        return ""
    return format_iso_stamp(value)


def highlight_numbers(text: str) -> str:
    """HTML-escape ``text`` and mark monetary and supply figures only."""
    escaped = html.escape(text)

    def wrap(match: re.Match[str]) -> str:
        token = match.group(0)
        if _YEAR.fullmatch(token):
            return token
        rest = escaped[match.end() : match.end() + 16].lstrip().lower()
        if rest.startswith("decimal"):
            return token
        return (
            f'<mark class="unbound" title="no receipt field, no unit, no as-of time">{token}</mark>'
        )

    return _NUMBER.sub(wrap, escaped)

"""Prompt for the fixed six-line memo.

The model is asked for ``lines``, ``claims``, ``entities``, and
``unavailable``. Display text is not part of the reply. A retry lists rule
ids and claim ids. Claim values and ``detail`` are left out. A non-empty
``secret`` is stripped from the text so a key that arrived inside a body
does not stay in the prompt.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from proofline.claims.models import LINE_IDS, UNAVAILABLE_TEXT


class ViolationNote(Protocol):
    """The fields a retry may quote. ``detail`` is ignored."""

    rule: str
    claim_id: str | None
    detail: str


@dataclass(frozen=True)
class EvidenceItem:
    """One receipt the drafter may cite. ``body_json`` is canonical JSON."""

    receipt_id: str
    endpoint_key: str
    body_json: str


def system_prompt() -> str:
    """Instructions for the fixed memo. Names the six line ids and no seventh."""
    listing = "\n".join(LINE_IDS)
    return (
        "Return one JSON object with the keys lines, claims, entities, and unavailable.\n"
        "Do not include display text.\n"
        "The lines are exactly these ids, in this order:\n"
        f"{listing}\n"
        "No other line is allowed.\n"
        f"A missing line uses this text: {UNAVAILABLE_TEXT}\n"
    )


def draft_messages(
    evidence: list[EvidenceItem],
    *,
    secret: str = "",
) -> list[dict[str, str]]:
    """System instructions plus one data envelope. ``secret`` is removed."""
    return [
        {"role": "system", "content": _strip(system_prompt(), secret)},
        {"role": "user", "content": _strip(_envelope(evidence), secret)},
    ]


def baseline_messages(
    evidence: list[EvidenceItem],
    *,
    secret: str = "",
) -> list[dict[str, str]]:
    """Plain-agent prompt. Same receipt envelope, no firewall rules.

    Asks for a short prose memo and for 24h volume in USD. ``secret`` is
    removed. The text does not ask the model to invent a figure.
    """
    system = (
        "Write a short prose memo from the receipts.\n"
        "Include 24h volume in USD when you answer.\n"
    )
    return [
        {"role": "system", "content": _strip(system, secret)},
        {"role": "user", "content": _strip(_envelope(evidence), secret)},
    ]


def _envelope(evidence: list[EvidenceItem]) -> str:
    blocks: list[str] = []
    for item in evidence:
        blocks.append(
            f'<receipt id="{item.receipt_id}" endpoint="{item.endpoint_key}">\n'
            f"{item.body_json}\n"
            "</receipt>"
        )
    return "Evidence follows.\n" + "\n".join(blocks)


def retry_message(notes: list[ViolationNote], *, secret: str = "") -> str:
    """Ask for another draft. Quotes rule ids and claim ids, not values."""
    rows = ["The draft was blocked. Return the JSON again."]
    for note in notes:
        claim = note.claim_id if note.claim_id else "none"
        rows.append(f"{note.rule} {claim}")
    return _strip("\n".join(rows), secret)


def _strip(text: str, secret: str) -> str:
    if secret == "":
        return text
    return text.replace(secret, "")

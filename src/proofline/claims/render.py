"""Render a memo template and its display string.

The template keeps ``{{claim:id}}`` and ``{{entity:id}}`` placeholders. Display
text rounds with ``ROUND_HALF_EVEN`` and does not write the rounded value back
onto the claim. USD at or above 1000 uses a K, M, B, or T suffix with two
decimals. Smaller USD amounts and percents use two decimals. Token amounts use
grouping and keep their fractional digits.
"""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Decimal

from proofline.canonical import canonical_json
from proofline.claims.models import UNAVAILABLE_TEXT, Claim, Entity, Memo

_CENTS = Decimal("0.01")
_SCALES: tuple[tuple[Decimal, str], ...] = (
    (Decimal(1000000000000), "T"),
    (Decimal(1000000000), "B"),
    (Decimal(1000000), "M"),
    (Decimal(1000), "K"),
)


class RenderError(Exception):
    """The memo cites a claim or entity that is not on the memo."""


def template(memo: Memo) -> str:
    """Return the six-line template. Unavailable lines use the exact sentence."""
    rows: list[str] = []
    for line in memo.lines:
        if line.status == "unavailable":
            sentence = _unavailable_text(memo, line.line_id)
            rows.append(f"{line.line_id} {sentence}")
        elif line.claim_id is not None:
            rows.append(f"{line.line_id} {{{{claim:{line.claim_id}}}}}")
        else:
            rows.append(f"{line.line_id} {{{{entity:{line.entity_id}}}}}")
    return "\n".join(rows)


def display(memo: Memo) -> str:
    """Substitute each placeholder. Raises ``RenderError`` when a target is missing."""
    rendered = template(memo)
    for claim in memo.claims:
        placeholder = "{{claim:" + claim.claim_id + "}}"
        rendered = rendered.replace(placeholder, format_value(claim.value, claim.unit))
    for entity in memo.entities:
        placeholder = "{{entity:" + entity.entity_id + "}}"
        rendered = rendered.replace(placeholder, entity.name)
    if "{{claim:" in rendered or "{{entity:" in rendered:
        raise RenderError("placeholder has no claim or entity")
    return rendered


def format_value(value: str, unit: str) -> str:
    """Format one claim value. ``value`` itself is not modified."""
    number = Decimal(value)
    if unit == "usd":
        return _format_usd(number)
    if unit == "percent":
        return _format_percent(number)
    if unit == "tokens":
        return _format_tokens(number)
    if unit == "ratio":
        return canonical_json(number).decode("utf-8")
    raise RenderError(f"unknown unit: {unit}")


def _unavailable_text(memo: Memo, line_id: str) -> str:
    for row in memo.unavailable:
        if row.line_id == line_id:
            return row.text
    return UNAVAILABLE_TEXT


def _format_usd(number: Decimal) -> str:
    sign = "-" if number < 0 else ""
    magnitude = abs(number)
    for scale, suffix in _SCALES:
        if magnitude >= scale:
            return sign + _two_decimals(magnitude / scale) + suffix
    if magnitude > 0 and magnitude < 1:
        return sign + _significant_figures(magnitude, 4)
    return sign + _two_decimals(magnitude)


def _format_percent(number: Decimal) -> str:
    return _two_decimals(number) + "%"


def _format_tokens(number: Decimal) -> str:
    rendered = format(number, "f")
    sign = ""
    if rendered.startswith("-"):
        sign = "-"
        rendered = rendered[1:]
    whole, separator, fraction = rendered.partition(".")
    grouped = f"{int(whole):,}"
    if separator and fraction.rstrip("0"):
        return f"{sign}{grouped}.{fraction.rstrip('0')}"
    return f"{sign}{grouped}"


def _two_decimals(number: Decimal) -> str:
    quantized = number.quantize(_CENTS, rounding=ROUND_HALF_EVEN)
    return f"{quantized:.2f}"


def _significant_figures(number: Decimal, digits: int) -> str:
    if number == 0:
        return "0.00"
    shift = digits - 1 - number.adjusted()
    quantum = Decimal(1).scaleb(-shift)
    quantized = number.quantize(quantum, rounding=ROUND_HALF_EVEN)
    return format(quantized, "f")


def claim_placeholder(claim: Claim) -> str:
    """The placeholder text for ``claim``."""
    return "{{claim:" + claim.claim_id + "}}"


def entity_placeholder(entity: Entity) -> str:
    """The placeholder text for ``entity``."""
    return "{{entity:" + entity.entity_id + "}}"

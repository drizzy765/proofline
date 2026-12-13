"""Refetch CoinGecko receipts for a saved memo into a new bundle.

The source file is never mutated. A failed row is rendered
``not available from CoinGecko``. The freshness record is hashed into the
new bundle; the old bundle stays independently verifiable.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from proofline.bundle import bundle_hash
from proofline.canonical import canonical_json, sha256_hex
from proofline.claims.models import UNAVAILABLE_TEXT, Memo
from proofline.timestamps import format_utc, parse_iso

DISCLOSE_LINES: tuple[tuple[str, str], ...] = (
    ("price_usd", "price"),
    ("market_cap_usd", "mcap"),
    ("pool_liquidity_usd", "liquidity"),
    ("top_holder_concentration", "holder concentration"),
)


def percent_delta(old: Decimal, new: Decimal) -> str:
    """``+0.4%``, ``−3.2%``, or ``unchanged``. Unicode minus. One decimal."""
    if old == 0:
        if new == 0:
            return "unchanged"
        return UNAVAILABLE_TEXT
    change = ((new - old) / old * Decimal(100)).quantize(Decimal("0.1"))
    if change == 0:
        return "unchanged"
    sign = "+" if change > 0 else "\u2212"
    return f"{sign}{abs(change)}%"


def claim_map(memo: Memo) -> dict[str, tuple[str, str]]:
    """``line_id -> (decimal value, as_of)`` for bound claims."""
    by_claim = {claim.claim_id: claim for claim in memo.claims}
    found: dict[str, tuple[str, str]] = {}
    for line in memo.lines:
        if line.status != "bound" or line.claim_id is None:
            continue
        claim = by_claim.get(line.claim_id)
        if claim is None:
            continue
        found[line.line_id] = (claim.value, claim.as_of)
    return found


def freshness_record(
    source: dict[str, Any],
    new_memo: Memo | None,
    *,
    refreshed_at: str,
) -> dict[str, Any]:
    """Per-claim old/new/delta. Missing new values use the unbound sentence."""
    report = source.get("report")
    old_memo = Memo.model_validate(report) if isinstance(report, dict) else None
    old_values = claim_map(old_memo) if old_memo is not None else {}
    new_values = claim_map(new_memo) if new_memo is not None else {}
    source_id = source.get("bundle_id")
    source_hash = source.get("bundle_hash")
    rows: list[dict[str, str | None]] = []
    for line_id, label in DISCLOSE_LINES:
        rows.append(_row(line_id, label, old_values.get(line_id), new_values.get(line_id)))
    return {
        "source_bundle_id": source_id if isinstance(source_id, str) else None,
        "source_bundle_hash": source_hash if isinstance(source_hash, str) else None,
        "refreshed_at": refreshed_at,
        "claims": rows,
    }


def disclosure_text(record: dict[str, Any]) -> str:
    """``Re-read 13 Dec 2026, 09:12 UTC · price +0.4%, …``."""
    raw = record.get("refreshed_at")
    parsed = parse_iso(raw) if isinstance(raw, str) else None
    stamp = format_utc(parsed) if parsed is not None else "unknown time"
    parts: list[str] = []
    claims = record.get("claims")
    if isinstance(claims, list):
        for item in claims:
            if not isinstance(item, dict):
                continue
            label = item.get("label")
            if not isinstance(label, str) or label == "":
                continue
            delta = item.get("delta")
            if not isinstance(delta, str) or delta == "":
                parts.append(f"{label} {UNAVAILABLE_TEXT}")
                continue
            parts.append(f"{label} {delta}")
    if not parts:
        return f"Re-read {stamp} · {UNAVAILABLE_TEXT}"
    return f"Re-read {stamp} · " + ", ".join(parts)


def attach_freshness(document: dict[str, Any], record: dict[str, Any]) -> dict[str, Any]:
    """Copy ``document`` with ``freshness`` inside the hashed body."""
    body = {key: value for key, value in document.items() if key not in {"bundle_hash", "anchor"}}
    body["freshness"] = record
    body["bundle_hash"] = sha256_hex(canonical_json(body))
    return body


def load_bundle(path: Path) -> dict[str, Any]:
    """Read one bundle object. Raises ``ValueError`` when it is not a memo file."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("bundle file is not JSON") from exc
    if not isinstance(payload, dict):
        raise ValueError("bundle is not an object")
    if payload.get("schema") != "proofline.bundle/v1":
        raise ValueError("bundle schema is missing")
    return payload


def mint_from_bundle(document: dict[str, Any]) -> str:
    """The Solana mint the memo is about."""
    report = document.get("report")
    if not isinstance(report, dict):
        raise ValueError("memo is missing")
    subject = report.get("subject")
    if not isinstance(subject, dict):
        raise ValueError("mint is missing")
    mint = subject.get("id")
    if not isinstance(mint, str) or mint == "":
        raise ValueError("mint is missing")
    return mint


def source_bytes_unchanged(path: Path, before: bytes) -> None:
    """Raise when the source file was written."""
    after = path.read_bytes()
    if after != before:
        raise RuntimeError("refresh mutated the source bundle")


def verify_source_hash(document: dict[str, Any]) -> None:
    """The source hash still matches its body (sanity before writing a child)."""
    stored = document.get("bundle_hash")
    if stored != bundle_hash(document):
        raise ValueError("source bundle hash mismatch")


def _row(
    line_id: str,
    label: str,
    old: tuple[str, str] | None,
    new: tuple[str, str] | None,
) -> dict[str, str | None]:
    if old is None or new is None:
        return {
            "id": line_id,
            "label": label,
            "old_value": old[0] if old is not None else None,
            "new_value": new[0] if new is not None else None,
            "old_as_of": old[1] if old is not None else None,
            "new_as_of": new[1] if new is not None else None,
            "delta": UNAVAILABLE_TEXT,
        }
    try:
        delta = percent_delta(Decimal(old[0]), Decimal(new[0]))
    except InvalidOperation:
        delta = UNAVAILABLE_TEXT
    return {
        "id": line_id,
        "label": label,
        "old_value": old[0],
        "new_value": new[0],
        "old_as_of": old[1],
        "new_as_of": new[1],
        "delta": delta,
    }


def iso_now(now: datetime | None = None) -> str:
    clock = now if now is not None else datetime.now(UTC)
    return clock.astimezone(UTC).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")

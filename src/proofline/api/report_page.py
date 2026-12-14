"""Turn one saved bundle into the six report lines and their receipts.

The page reads the bundle file. It does not call CoinGecko or Solana, and it
does not treat a rendered number as a new claim.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from proofline.claims.calc import CalcError, liquidity_to_mcap
from proofline.claims.models import LINE_IDS, UNAVAILABLE_TEXT, Memo

from proofline.claims.render import RenderError, format_value
from proofline.coingecko.catalog import Catalog, find_entry, load_catalog
from proofline.refresh import disclosure_text
from proofline.timestamps import format_iso_stamp

VERIFIED_SENTENCE = (
    "VERIFIED means the cited CoinGecko fields, the receipt chain, and the "
    "on-chain hash all match. It does not mean the full response was republished "
    "or that the price is still current. Freshness is a separate refetch check."
)
ATTRIBUTION_TEXT = "Data powered by"
ATTRIBUTION_URL = "https://www.coingecko.com/"

_LABELS = {
    "price_usd": "Price",
    "market_cap_usd": "Market cap",
    "fdv_usd": "FDV",
    "pool_liquidity_usd": "Best-pool liquidity",
    "top_holder_concentration": "Top-holder concentration",
    "security_flag": "Security flag",
}


class ReportNotFound(Exception):
    """No saved bundle uses this report id."""


class ReportPageError(Exception):
    """The bundle cannot be shown. The message has no claim values."""


class BlockedView(BaseModel):
    """A firewall block saved next to the bundles."""

    model_config = ConfigDict(extra="forbid")

    report_id: str
    rule: str
    claim_id: str | None = None
    detail: str
    claim_value: str | None = None
    receipt_value: str | None = None


class ReceiptDetail(BaseModel):
    """One cited field. ``value`` is the unrounded claim string."""

    model_config = ConfigDict(extra="forbid")

    receipt_id: str
    endpoint_key: str
    field_path: str
    unit: str
    subject_type: str
    subject_id: str
    as_of: str
    fetched_at: str
    value: str


UNKNOWN_REPORTED_TEXT = "unknown (as reported by CoinGecko)"

class LineView(BaseModel):
    """One fixed memo line prepared for the page."""

    model_config = ConfigDict(extra="forbid")

    line_id: str
    label: str
    status: Literal["bound", "unavailable"]
    kind: Literal["receipt", "calc", "entity", "unavailable"]
    button_text: str
    receipt: ReceiptDetail | None = None
    fn: str | None = None
    fn_version: str | None = None
    inputs: list[ReceiptDetail] = []


class ReportView(BaseModel):
    """The saved memo the report page can render."""

    model_config = ConfigDict(extra="forbid")

    report_id: str
    subject_id: str | None
    created_at: str
    lines: list[LineView]


@dataclass(frozen=True)
class DerivedRead:
    """One receipt-bound read computed only from the six lines."""

    text: str
    fn: str
    fn_version: str


def derived_reads(report: ReportView) -> list[DerivedRead]:
    """Build the derived reads shown under the six rows.

    Each read is computed by a whitelisted calculator over the bound claims, so
    it is receipt-bound without adding a line to the memo. An unavailable input,
    a zero market cap, or a parse failure drops the read (never an estimate).
    """
    liquidity = _bound_value(report, "pool_liquidity_usd")
    mcap = _bound_value(report, "market_cap_usd")
    if liquidity is None or mcap is None:
        return []
    try:
        ratio = liquidity_to_mcap({"liquidity": liquidity, "mcap": mcap})
    except CalcError:
        return []
    pct = ratio * Decimal(100)
    return [
        DerivedRead(
            text=f"Liquidity is {_fmt_pct(pct)} of market cap — {_liquidity_word(ratio)}.",
            fn="liquidity_to_mcap",
            fn_version="v1",
        )
    ]


def _bound_value(report: ReportView, line_id: str) -> Decimal | None:
    for line in report.lines:
        if line.line_id != line_id:
            continue
        if line.status != "bound" or line.receipt is None:
            return None
        try:
            return Decimal(line.receipt.value)
        except InvalidOperation:
            return None
    return None


def _fmt_pct(pct: Decimal) -> str:
    if pct < Decimal("0.01"):
        return f"{pct:.4f}%"
    return f"{pct:.2f}%"


def _liquidity_word(ratio: Decimal) -> str:
    if ratio < Decimal("0.01"):
        return "thin"
    if ratio < Decimal("0.05"):
        return "moderate"
    return "deep"


def default_bundles_dir() -> Path:
    """The repo directory that holds CLI-written bundles."""
    return Path(__file__).resolve().parents[3] / "examples" / "bundles"


def bound_line(report: ReportView, line_id: str) -> LineView:
    """Return one bound line. Raises ``ReportNotFound`` when the line is absent."""
    for line in report.lines:
        if line.line_id == line_id and line.status == "bound":
            return line
    raise ReportNotFound(line_id)


def load_blocked(report_id: str, directory: Path) -> BlockedView:
    """Load a blocked file whose ``report_id`` matches."""
    if not directory.is_dir():
        raise ReportNotFound(report_id)
    found: dict[str, object] | None = None
    for path in sorted(directory.glob("*.json")):
        try:
            parsed = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            raise ReportPageError("bundle file is not JSON") from None
        if not isinstance(parsed, dict) or parsed.get("blocked") is not True:
            continue
        if parsed.get("report_id") != report_id:
            continue
        if found is not None:
            raise ReportPageError("more than one bundle uses this report id")
        found = parsed
    if found is None:
        raise ReportNotFound(report_id)
    rule = found.get("rule")
    detail = found.get("detail")
    if not isinstance(rule, str) or not isinstance(detail, str):
        raise ReportPageError("block is incomplete")
    claim_id = found.get("claim_id")
    claim_value = found.get("claim_value")
    receipt_value = found.get("receipt_value")
    return BlockedView(
        report_id=report_id,
        rule=rule,
        claim_id=claim_id if isinstance(claim_id, str) else None,
        detail=detail,
        claim_value=claim_value if isinstance(claim_value, str) else None,
        receipt_value=receipt_value if isinstance(receipt_value, str) else None,
    )


REPORT_ID_ALIASES = {"bonk-2026-12-05": "hand-built"}


def find_bundle_path(report_id: str, directory: Path) -> Path:
    """Return the JSON file whose ``bundle_id`` is ``report_id``.

    Raises ``ReportNotFound`` when no file matches. Raises ``ReportPageError``
    when a file is not JSON or more than one file matches.
    """
    if not directory.is_dir():
        raise ReportNotFound(report_id)
    # Public alias for the recorded Bonk memo; the bundle id itself stays "hand-built".
    lookup_id = REPORT_ID_ALIASES.get(report_id, report_id)
    found: Path | None = None
    for path in sorted(directory.glob("*.json")):
        try:
            parsed = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            raise ReportPageError("bundle file is not JSON") from None
        if not isinstance(parsed, dict) or parsed.get("bundle_id") != lookup_id:
            continue
        if found is not None:
            raise ReportPageError("more than one bundle uses this report id")
        found = path
    if found is None:
        raise ReportNotFound(report_id)
    return found


def verify_command(filename: str, cluster: str) -> str:
    """CLI a judge can copy. ``filename`` is the basename under examples/bundles."""
    return f"proofline verify examples/bundles/{filename} --cluster {cluster}"


def bundle_cluster(document: dict[str, object]) -> str:
    """Cluster on the anchor, or mainnet-beta when the file is unanchored."""
    anchor = document.get("anchor")
    if isinstance(anchor, dict):
        cluster = anchor.get("cluster")
        if isinstance(cluster, str) and cluster != "":
            return cluster
    return "mainnet-beta"


def is_anchored(document: dict[str, object]) -> bool:
    """True when the bundle carries an anchor with a signature."""
    anchor = document.get("anchor")
    return (
        isinstance(anchor, dict)
        and isinstance(anchor.get("signature"), str)
        and anchor.get("signature") != ""
    )


def anchor_signature(document: dict[str, object]) -> str | None:
    """The memo transaction signature, or None when the bundle is unanchored."""
    if not is_anchored(document):
        return None
    signature = document["anchor"]["signature"]
    return signature if isinstance(signature, str) else None


def anchor_explorer_url(document: dict[str, object]) -> str | None:
    """The block-explorer link for the memo transaction, or None."""
    signature = anchor_signature(document)
    if signature is None:
        return None
    cluster = bundle_cluster(document)
    if cluster == "devnet":
        return f"https://explorer.solana.com/tx/{signature}?cluster=devnet"
    return f"https://solscan.io/tx/{signature}"


def age_text(created_at: str, now: datetime) -> str:
    """A short staleness label for a memo recorded at ``created_at``.

    Returns ``"today"``, ``"1 day old"``, ``"N days old"``, or ``""`` when the
    timestamp cannot be parsed. Human-facing copy uses ``recorded_at_text``.
    """
    try:
        created = datetime.fromisoformat(created_at)
    except ValueError:
        return ""
    if created.tzinfo is None:
        created = created.replace(tzinfo=now.tzinfo)
    days = (now.date() - created.date()).days
    if days <= 0:
        return "today"
    if days == 1:
        return "1 day old"
    return f"{days} days old"


def recorded_at_text(created_at: str, now: datetime | None = None) -> str:
    """Absolute UTC plus relative age for a memo's ``created_at`` ISO stamp."""
    return format_iso_stamp(created_at, now)


_STAMP_MONTHS = (
    "JAN",
    "FEB",
    "MAR",
    "APR",
    "MAY",
    "JUN",
    "JUL",
    "AUG",
    "SEP",
    "OCT",
    "NOV",
    "DEC",
)


def reread_stamp_text(created_at: str) -> str:
    """``RE-READ 13 DEC 13:05`` for a bundle that came from a later read."""
    try:
        created = datetime.fromisoformat(created_at)
    except ValueError:
        return "RE-READ"
    if created.tzinfo is None:
        created = created.replace(tzinfo=UTC)
    created = created.astimezone(UTC)
    month = _STAMP_MONTHS[created.month - 1]
    return f"RE-READ {created.day} {month} {created.hour:02d}:{created.minute:02d}"


def freshness_fields(document: dict[str, object]) -> tuple[str | None, str | None]:
    """Disclosure sentence and the source report id, or ``(None, None)``."""
    raw = document.get("freshness")
    if not isinstance(raw, dict):
        return None, None
    source = raw.get("source_bundle_id")
    source_id = source if isinstance(source, str) and source != "" else None
    return disclosure_text(raw), source_id


def load_report(report_id: str, directory: Path, catalog: Catalog | None = None) -> ReportView:
    """Load the bundle whose ``bundle_id`` is ``report_id``.

    Raises ``ReportNotFound`` when no file matches. Raises ``ReportPageError``
    when the file is not a showable memo.
    """
    document = _read_bundle(report_id, directory)
    return view_document(document, load_catalog() if catalog is None else catalog)


def view_document(document: object, catalog: Catalog) -> ReportView:
    """Build the page model from an already loaded bundle document."""
    if not isinstance(document, dict):
        raise ReportPageError("bundle is not an object")
    report = document.get("report")
    try:
        memo = Memo.model_validate(report)
    except ValidationError:
        raise ReportPageError("memo schema is invalid") from None
    if document.get("bundle_id") != memo.report_id:
        raise ReportPageError("bundle id does not match the report")
    receipts = _receipt_map(document.get("receipts"))
    return ReportView(
        report_id=memo.report_id,
        subject_id=None if memo.subject is None else memo.subject.id,
        created_at=memo.created_at,
        lines=[_line(memo, line_id, receipts, catalog) for line_id in LINE_IDS],
    )


def _read_bundle(report_id: str, directory: Path) -> dict[str, object]:
    path = find_bundle_path(report_id, directory)
    parsed = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(parsed, dict):
        raise ReportPageError("bundle is not an object")
    return parsed


def _line(
    memo: Memo, line_id: str, receipts: dict[str, dict[str, object]], catalog: Catalog
) -> LineView:
    matches = [line for line in memo.lines if line.line_id == line_id]
    if len(matches) != 1 or [line.line_id for line in memo.lines] != list(LINE_IDS):
        raise ReportPageError("line order is wrong")
    line = matches[0]
    label = _LABELS[line_id]
    if line.status == "unavailable":
        return LineView(
            line_id=line_id,
            label=label,
            status="unavailable",
            kind="unavailable",
            button_text=_unavailable(memo, line_id),
        )
    if line.entity_id is not None:
        return _entity_line(memo, line_id, label, line.entity_id, receipts, catalog)
    claim = _claim(memo, line.claim_id)
    if claim.binding.kind == "calc":
        return _calc_line(memo, line_id, label, claim, receipts, catalog)
    return _receipt_line(line_id, label, _detail(claim, receipts, catalog))


def _receipt_line(line_id: str, label: str, detail: ReceiptDetail) -> LineView:
    return LineView(
        line_id=line_id,
        label=label,
        status="bound",
        kind="receipt",
        button_text=_button_text(detail.value, detail.unit),
        receipt=detail,
    )


def _calc_line(memo, line_id: str, label: str, claim, receipts, catalog: Catalog) -> LineView:
    binding = claim.binding
    inputs: list[ReceiptDetail] = []
    for claim_id in binding.inputs:
        source = _claim(memo, claim_id)
        if source.binding.kind != "receipt":
            raise ReportPageError("calculator input is not a receipt")
        inputs.append(_detail(source, receipts, catalog))
    return LineView(
        line_id=line_id,
        label=label,
        status="bound",
        kind="calc",
        button_text=_button_text(claim.value, claim.unit),
        fn=binding.fn,
        fn_version=binding.fn_version,
        inputs=inputs,
    )


def _entity_receipt(entity, receipts, catalog: Catalog) -> ReceiptDetail:
    receipt = _require_receipt(receipts, entity.binding.receipt_id)
    entry = find_entry(catalog, _text(receipt, "endpoint_key"), entity.binding.field_path)
    if entry is None:
        raise ReportPageError("catalog has no field")
    fetched_at = _text(receipt, "fetched_at")
    return ReceiptDetail(
        receipt_id=entity.binding.receipt_id,
        endpoint_key=_text(receipt, "endpoint_key"),
        field_path=entity.binding.field_path,
        unit=entry.unit,
        subject_type=entity.subject.type,
        subject_id=entity.subject.id,
        as_of=fetched_at,
        fetched_at=fetched_at,
        value=entity.name,
    )


def _entity_line(memo, line_id, label, entity_id: str, receipts, catalog: Catalog) -> LineView:
    matches = [entity for entity in memo.entities if entity.entity_id == entity_id]
    if len(matches) != 1:
        raise ReportPageError("entity is missing")
    entity = matches[0]
    if entity.name == "":
        raise ReportPageError("entity name is empty")
    if entity.name == "unknown":
        # CoinGecko returned is_honeypot "unknown": the field is bound, so say so.
        return LineView(
            line_id=line_id,
            label=label,
            status="bound",
            kind="entity",
            button_text=UNKNOWN_REPORTED_TEXT,
            receipt=_entity_receipt(entity, receipts, catalog),
        )
    detail = _entity_receipt(entity, receipts, catalog)
    return LineView(
        line_id=line_id,
        label=label,
        status="bound",
        kind="entity",
        button_text=entity.name,
        receipt=detail,
    )


def _detail(claim, receipts, catalog: Catalog) -> ReceiptDetail:
    if claim.binding.kind != "receipt":
        raise ReportPageError("claim is not a receipt")
    receipt = _require_receipt(receipts, claim.binding.receipt_id)
    endpoint = _text(receipt, "endpoint_key")
    entry = find_entry(catalog, endpoint, claim.binding.field_path)
    if entry is None:
        raise ReportPageError("catalog has no field")
    if entry.unit != claim.unit:
        raise ReportPageError("unit does not match the catalog")
    return ReceiptDetail(
        receipt_id=claim.binding.receipt_id,
        endpoint_key=endpoint,
        field_path=claim.binding.field_path,
        unit=entry.unit,
        subject_type=claim.subject.type,
        subject_id=claim.subject.id,
        as_of=claim.as_of,
        fetched_at=_text(receipt, "fetched_at"),
        value=claim.value,
    )


def _unavailable(memo: Memo, line_id: str) -> str:
    texts = [row.text for row in memo.unavailable if row.line_id == line_id]
    if texts != [UNAVAILABLE_TEXT]:
        raise ReportPageError("unavailable sentence is wrong")
    return UNAVAILABLE_TEXT


def _claim(memo: Memo, claim_id: str | None):
    if claim_id is None:
        raise ReportPageError("bound line has no claim")
    matches = [claim for claim in memo.claims if claim.claim_id == claim_id]
    if len(matches) != 1:
        raise ReportPageError("claim is missing")
    return matches[0]


def _receipt_map(rows: object) -> dict[str, dict[str, object]]:
    if not isinstance(rows, list):
        raise ReportPageError("receipts are missing")
    found: dict[str, dict[str, object]] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ReportPageError("receipt is not an object")
        receipt_id = row.get("receipt_id")
        if not isinstance(receipt_id, str) or receipt_id == "":
            raise ReportPageError("receipt id is missing")
        found[receipt_id] = row
    return found


def _require_receipt(receipts: dict[str, dict[str, object]], receipt_id: str) -> dict[str, object]:
    receipt = receipts.get(receipt_id)
    if receipt is None:
        raise ReportPageError("receipt is missing")
    return receipt


def _text(receipt: dict[str, object], key: str) -> str:
    value = receipt.get(key)
    if not isinstance(value, str) or value == "":
        raise ReportPageError("receipt field is missing")
    return value


def _button_text(value: str, unit: str) -> str:
    try:
        return format_value(value, unit)
    except RenderError:
        raise ReportPageError("claim value cannot be shown") from None


def citation_text(
    line: LineView,
    *,
    name: str | None = None,
    bundle_hash: str | None = None,
    signature: str | None = None,
) -> str:
    """A copyable citation for one memo line. No new claim, just the bound data."""
    head = f"{line.label} {line.button_text}"
    if name:
        head = f"{name} {line.label.lower()} {line.button_text}"
    parts = [head]
    if line.kind == "calc":
        parts.append(f"(calculator {line.fn} {line.fn_version})")
        if line.inputs:
            first = line.inputs[0]
            parts.append(
                f"— CoinGecko {first.endpoint_key} {first.field_path}, as of {first.as_of}"
            )
    elif line.receipt is not None:
        receipt = line.receipt
        parts.append(
            f"— CoinGecko {receipt.endpoint_key} {receipt.field_path}, as of {receipt.as_of}"
        )
    if bundle_hash:
        parts.append(f"bundle {bundle_hash[:16]}…")
    if signature:
        parts.append(f"verified on Solana tx {signature[:20]}…")
    return " ".join(parts)

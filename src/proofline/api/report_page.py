"""Turn one saved bundle into the six report lines and their receipts.

The page reads the bundle file. It does not call CoinGecko or Solana, and it
does not treat a rendered number as a new claim.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from proofline.claims.models import LINE_IDS, UNAVAILABLE_TEXT, Memo
from proofline.claims.render import RenderError, format_value
from proofline.coingecko.catalog import Catalog, find_entry, load_catalog

VERIFIED_SENTENCE = (
    "VERIFIED means the cited CoinGecko fields, the receipt chain, and the "
    "on-chain hash all match. It does not mean the full response was republished "
    "or that the price is still current. Freshness is a separate refetch check."
)
ATTRIBUTION_TEXT = "Powered by CoinGecko API"
_UNKNOWN_SECURITY = "unknown (as reported by CoinGecko)"
ATTRIBUTION_URL = "https://www.coingecko.com/en/api/"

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


def default_bundles_dir() -> Path:
    """The repo directory that holds CLI-written bundles."""
    return Path(__file__).resolve().parents[3] / "examples" / "bundles"


def bound_line(report: ReportView, line_id: str) -> LineView:
    """Return one bound line. Raises ``ReportNotFound`` when the line is absent."""
    for line in report.lines:
        if line.line_id == line_id and line.status == "bound":
            return line
    raise ReportNotFound(line_id)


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
    if not directory.is_dir():
        raise ReportNotFound(report_id)
    found: dict[str, object] | None = None
    for path in sorted(directory.glob("*.json")):
        try:
            parsed = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            raise ReportPageError("bundle file is not JSON") from None
        if not isinstance(parsed, dict) or parsed.get("bundle_id") != report_id:
            continue
        if found is not None:
            raise ReportPageError("more than one bundle uses this report id")
        found = parsed
    if found is None:
        raise ReportNotFound(report_id)
    return found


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


def _entity_line(memo, line_id, label, entity_id: str, receipts, catalog: Catalog) -> LineView:
    matches = [entity for entity in memo.entities if entity.entity_id == entity_id]
    if len(matches) != 1:
        raise ReportPageError("entity is missing")
    entity = matches[0]
    if entity.name == "":
        raise ReportPageError("entity name is empty")
    receipt = _require_receipt(receipts, entity.binding.receipt_id)
    entry = find_entry(catalog, _text(receipt, "endpoint_key"), entity.binding.field_path)
    if entry is None:
        raise ReportPageError("catalog has no field")
    fetched_at = _text(receipt, "fetched_at")
    detail = ReceiptDetail(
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
    button_text = entity.name
    if line_id == "security_flag" and entity.name == "unknown":
        button_text = _UNKNOWN_SECURITY
    return LineView(
        line_id=line_id,
        label=label,
        status="bound",
        kind="entity",
        button_text=button_text,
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

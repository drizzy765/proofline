"""Ten-mint table from recorded bundles. No CoinGecko call, no new claims."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from proofline.api.recorded import (
    display_title,
    replay_help,
    resolve_recorded,
    unique_mints,
)
from proofline.api.report_page import (
    ReportNotFound,
    ReportPageError,
    age_text,
    find_bundle_path,
    is_anchored,
    load_report,
    recorded_at_text,
)
from proofline.claims.calc import CalcError, liquidity_to_mcap
from proofline.claims.models import UNAVAILABLE_TEXT
from proofline.coingecko.catalog import Catalog

MAX_BATCH = 10
_SPLIT = re.compile(r"[\s,]+")


def parse_queries(raw: str) -> list[str]:
    """Split a paste on commas or whitespace. Empty input means the ten recorded mints."""
    text = raw.strip()
    if text == "":
        return [memo["mint"] for memo in unique_mints()]
    seen: set[str] = set()
    out: list[str] = []
    for part in _SPLIT.split(text):
        item = part.strip()
        if item == "" or item.lower() in seen:
            continue
        seen.add(item.lower())
        out.append(item)
        if len(out) == MAX_BATCH:
            break
    return out


def batch_payload(raw: str, directory: Path, catalog: Catalog) -> dict[str, Any]:
    """JSON for GET /api/batch. Unknown queries stay 200 with unbound cells."""
    queries = parse_queries(raw)
    return {
        "kind": "batch",
        "rows": [row_for_query(query, directory, catalog) for query in queries],
    }


def row_for_query(query: str, directory: Path, catalog: Catalog) -> dict[str, Any]:
    """One table row. Unknown or unreadable input uses the frozen unavailable sentence."""
    recorded = resolve_recorded(query)
    if recorded is None:
        return _unknown_row(query)
    try:
        report = load_report(recorded["report_id"], directory, catalog)
        path = find_bundle_path(recorded["report_id"], directory)
        document = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(document, dict):
            return _unknown_row(query)
    except (ReportNotFound, ReportPageError, OSError, UnicodeError, json.JSONDecodeError):
        return _unknown_row(query)
    title = display_title(recorded["name"], recorded["symbol"]) or recorded["name"]
    created = report.created_at
    return {
        "kind": "memo",
        "query": query,
        "token": title,
        "report_id": recorded["report_id"],
        "mint": recorded["mint"],
        "share_path": f"/r/{recorded['report_id']}",
        "message": None,
        "price": _cell(report, "price_usd"),
        "mcap": _cell(report, "market_cap_usd"),
        "liq_mcap": _liq_mcap(report),
        "top10": _cell(report, "top_holder_concentration"),
        "verdict": "anchored" if is_anchored(document) else "unanchored",
        "age": recorded_at_text(created),
        "age_relative": age_text(created, datetime.now(UTC)),
    }


def _unknown_row(query: str) -> dict[str, Any]:
    return {
        "kind": "unknown",
        "query": query,
        "token": query,
        "report_id": None,
        "mint": None,
        "share_path": None,
        "message": replay_help(),
        "price": UNAVAILABLE_TEXT,
        "mcap": UNAVAILABLE_TEXT,
        "liq_mcap": UNAVAILABLE_TEXT,
        "top10": UNAVAILABLE_TEXT,
        "verdict": UNAVAILABLE_TEXT,
        "age": UNAVAILABLE_TEXT,
        "age_relative": None,
    }


def _cell(report: Any, line_id: str) -> str:
    for line in report.lines:
        if line.line_id != line_id:
            continue
        if line.status == "bound" and line.button_text.strip() != "":
            return line.button_text
        return UNAVAILABLE_TEXT
    return UNAVAILABLE_TEXT


def _liq_mcap(report: Any) -> str:
    liquidity = _bound_decimal(report, "pool_liquidity_usd")
    mcap = _bound_decimal(report, "market_cap_usd")
    if liquidity is None or mcap is None:
        return UNAVAILABLE_TEXT
    try:
        ratio = liquidity_to_mcap({"liquidity": liquidity, "mcap": mcap})
    except CalcError:
        return UNAVAILABLE_TEXT
    pct = ratio * Decimal(100)
    if pct < Decimal("0.01"):
        return f"{pct:.4f}%"
    if pct > Decimal(100):
        return (
            f"{pct:.2f}% — reserve exceeds market cap; "
            "the pool reserve includes the quote asset"
        )
    return f"{pct:.2f}%"


def _bound_decimal(report: Any, line_id: str) -> Decimal | None:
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

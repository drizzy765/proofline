"""The report view reads the saved bundle and does not call out."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from proofline.api.report_page import (
    UNAVAILABLE_TEXT,
    LineView,
    ReceiptDetail,
    ReportNotFound,
    ReportPageError,
    ReportView,
    age_text,
    anchor_explorer_url,
    derived_reads,
    is_anchored,
    load_report,
    view_document,
)
from proofline.claims.models import LINE_IDS
from proofline.claims.render import format_value
from proofline.coingecko.catalog import load_catalog

_ROOT = Path(__file__).resolve().parents[1]
_BUNDLE = _ROOT / "examples" / "bundles" / "bonk-2026-12-05.json"


def test_hand_built_lines_match_the_bundle() -> None:
    before = _BUNDLE.read_bytes()
    document = json.loads(before)
    view = load_report("hand-built", _BUNDLE.parent, load_catalog())
    assert _BUNDLE.read_bytes() == before
    assert view.report_id == "hand-built"
    assert [line.line_id for line in view.lines] == list(LINE_IDS)
    claims = {claim["claim_id"]: claim for claim in document["report"]["claims"]}
    receipts = {row["receipt_id"]: row for row in document["receipts"]}
    for line in view.lines:
        if line.kind == "calc":
            claim = claims["c5"]
            assert line.fn == "top_n_share"
            assert line.fn_version == "v1"
            assert line.receipt is None
            assert line.button_text == format_value(claim["value"], claim["unit"])
            for item, claim_id in zip(line.inputs, claim["binding"]["inputs"], strict=True):
                _assert_receipt(item, claims[claim_id], receipts)
            continue
        if line.kind == "unavailable":
            assert line.button_text == "not available from CoinGecko"
            assert line.receipt is None
            continue
        if line.kind == "entity":
            entity = document["report"]["entities"][0]
            assert line.receipt is not None
            assert line.button_text == (
                "unknown (as reported by CoinGecko)" if entity["name"] == "unknown" else entity["name"]
            )
            assert line.receipt.value == entity["name"]
            assert line.receipt.unit == "enum"
            assert line.receipt.endpoint_key == "onchain_token_info"
            assert line.receipt.field_path == entity["binding"]["field_path"]
            assert line.receipt.subject_id == entity["subject"]["id"]
            assert line.receipt.as_of == receipts[entity["binding"]["receipt_id"]]["fetched_at"]
            continue
        source = document["report"]["lines"]
        cited = next(row for row in source if row["line_id"] == line.line_id)
        assert line.receipt is not None
        _assert_receipt(line.receipt, claims[cited["claim_id"]], receipts)
        assert line.button_text == format_value(line.receipt.value, line.receipt.unit)


def test_unknown_report_is_not_found(tmp_path: Path) -> None:
    with pytest.raises(ReportNotFound):
        load_report("missing", tmp_path, load_catalog())


def test_unavailable_line_uses_the_exact_sentence() -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    document["report"]["lines"][0]["status"] = "unavailable"
    document["report"]["lines"][0]["claim_id"] = None
    document["report"]["unavailable"] = [{"line_id": "price_usd", "text": UNAVAILABLE_TEXT}]
    view = view_document(document, load_catalog())
    price = view.lines[0]
    assert price.status == "unavailable"
    assert price.button_text == "not available from CoinGecko"
    assert price.receipt is None


def test_a_different_unavailable_sentence_is_refused() -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    document["report"]["lines"][0]["status"] = "unavailable"
    document["report"]["lines"][0]["claim_id"] = None
    document["report"]["unavailable"] = [
        {"line_id": "price_usd", "text": "estimated from nearby pools"}
    ]
    with pytest.raises(ReportPageError):
        view_document(document, load_catalog())


def test_age_text_counts_days_and_handles_unparseable() -> None:
    now = datetime(2026, 12, 12, tzinfo=UTC)
    assert age_text("2026-12-12T10:00:00Z", now) == "today"
    assert age_text("2026-12-11T10:00:00Z", now) == "1 day old"
    assert age_text("2026-12-05T13:24:50Z", now) == "7 days old"
    assert age_text("not-a-date", now) == ""


def test_anchor_helpers_match_the_bundle() -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    assert is_anchored(document) is True
    url = anchor_explorer_url(document)
    assert url == "https://solscan.io/tx/" + document["anchor"]["signature"]
    bare = {key: value for key, value in document.items() if key != "anchor"}
    assert is_anchored(bare) is False
    assert anchor_explorer_url(bare) is None


def test_derived_read_is_receipt_bound_and_exact() -> None:
    report = ReportView(
        report_id="r",
        subject_id="m",
        created_at="2026-12-05T00:00:00Z",
        lines=[
            _receipt_line("pool_liquidity_usd", "110"),
            _receipt_line("market_cap_usd", "100000"),
        ],
    )
    reads = derived_reads(report)
    assert len(reads) == 1
    assert reads[0].fn == "liquidity_to_mcap"
    assert reads[0].fn_version == "v1"
    assert reads[0].text == "Liquidity is 0.11% of market cap — thin."


def test_derived_read_dropped_when_market_cap_is_missing() -> None:
    report = ReportView(
        report_id="r",
        subject_id="m",
        created_at="2026-12-05T00:00:00Z",
        lines=[_receipt_line("pool_liquidity_usd", "110")],
    )
    assert derived_reads(report) == []


def test_recorded_bundle_has_a_liquidity_derived_read() -> None:
    view = load_report("hand-built", _BUNDLE.parent, load_catalog())
    reads = derived_reads(view)
    assert reads
    assert all(read.fn == "liquidity_to_mcap" for read in reads)


def _receipt_line(line_id: str, value: str) -> LineView:
    return LineView(
        line_id=line_id,
        label=line_id,
        status="bound",
        kind="receipt",
        button_text=value,
        receipt=ReceiptDetail(
            receipt_id="r1",
            endpoint_key="onchain_token",
            field_path="/data/attributes/x",
            unit="usd",
            subject_type="solana_mint",
            subject_id="m",
            as_of="t",
            fetched_at="t",
            value=value,
        ),
    )


def _assert_receipt(detail, claim: dict, receipts: dict) -> None:
    receipt = receipts[claim["binding"]["receipt_id"]]
    assert detail.receipt_id == claim["binding"]["receipt_id"]
    assert detail.endpoint_key == receipt["endpoint_key"]
    assert detail.field_path == claim["binding"]["field_path"]
    assert detail.unit == claim["unit"]
    assert detail.subject_type == claim["subject"]["type"]
    assert detail.subject_id == claim["subject"]["id"]
    assert detail.as_of == claim["as_of"]
    assert detail.fetched_at == receipt["fetched_at"]
    assert detail.value == claim["value"]

"""Display rules. Values are synthetic and the Bonk fixtures are not read."""

from __future__ import annotations

import re

import pytest

from proofline.claims.models import LINE_IDS, Memo
from proofline.claims.render import RenderError, display, format_value, template

_PLACEHOLDER = re.compile(r"\{\{(?:claim|entity):[A-Za-z0-9_]+\}\}")


def _memo() -> Memo:
    subject = {"type": "solana_mint", "id": "mint"}
    claims = [
        ("c1", "price_usd", "1500", "usd", "/price"),
        ("c2", "market_cap_usd", "999", "usd", "/mcap"),
        ("c3", "fdv_usd", "1000", "usd", "/fdv"),
        ("c4", "pool_liquidity_usd", "2.5", "usd", "/pool"),
    ]
    claim_rows = [
        {
            "claim_id": claim_id,
            "metric": metric,
            "value": value,
            "unit": unit,
            "subject": subject,
            "as_of": "2026-12-05T00:00:00Z",
            "binding": {"kind": "receipt", "receipt_id": "run-1:0", "field_path": path},
        }
        for claim_id, metric, value, unit, path in claims
    ]
    claim_rows.append(
        {
            "claim_id": "c5",
            "metric": "top_n_share_pct",
            "value": "12.5",
            "unit": "percent",
            "subject": subject,
            "as_of": "2026-12-05T00:00:00Z",
            "binding": {
                "kind": "calc",
                "fn": "top_n_share",
                "fn_version": "v1",
                "inputs": [],
                "roles": [],
                "n": 0,
            },
        }
    )
    lines = [
        {"line_id": "price_usd", "status": "bound", "claim_id": "c1"},
        {"line_id": "market_cap_usd", "status": "bound", "claim_id": "c2"},
        {"line_id": "fdv_usd", "status": "bound", "claim_id": "c3"},
        {"line_id": "pool_liquidity_usd", "status": "bound", "claim_id": "c4"},
        {"line_id": "top_holder_concentration", "status": "bound", "claim_id": "c5"},
        {"line_id": "security_flag", "status": "bound", "entity_id": "e1"},
    ]
    return Memo.model_validate(
        {
            "schema": "proofline.memo/v1",
            "report_id": "report-1",
            "run_id": "run-1",
            "created_at": "2026-12-05T00:00:00Z",
            "input": {"kind": "solana_mint", "raw": "mint"},
            "resolution": {"status": "mint_given"},
            "subject": subject,
            "model": {"name": "hand-built", "provider": "proofline"},
            "lines": lines,
            "claims": claim_rows,
            "entities": [
                {
                    "entity_id": "e1",
                    "name": "unknown",
                    "subject": subject,
                    "binding": {
                        "kind": "receipt",
                        "receipt_id": "run-1:0",
                        "field_path": "/flag",
                    },
                }
            ],
        }
    )


def test_template_lists_the_six_lines_without_bare_digits() -> None:
    memo = _memo()
    text = template(memo)
    outside = _PLACEHOLDER.sub("", text)

    assert [line.line_id for line in memo.lines] == list(LINE_IDS)
    assert outside.splitlines()[0].startswith("price_usd")
    assert not any(character.isdigit() for character in outside)


def test_display_formats_without_rewriting_the_claim() -> None:
    memo = _memo()
    before = [claim.value for claim in memo.claims]

    rendered = display(memo)

    assert [claim.value for claim in memo.claims] == before
    assert "1.50K" in rendered
    assert "999.00" in rendered
    assert "1.00K" in rendered
    assert "2.50" in rendered
    assert "12.50%" in rendered
    assert "unknown" in rendered


def test_rounding_and_tokens() -> None:
    assert format_value("12.344", "percent") == "12.34%"
    assert format_value("12.346", "percent") == "12.35%"
    assert format_value("-1500", "usd") == "-1.50K"
    assert format_value("1234567.50", "tokens") == "1,234,567.5"


def test_usd_below_one_uses_four_significant_figures() -> None:
    assert format_value("0.00001234", "usd") == "0.00001234"
    assert format_value("0.000012346", "usd") == "0.00001235"
    assert format_value("0.000012345", "usd") == "0.00001234"
    assert format_value("0.000012355", "usd") == "0.00001236"
    assert format_value("0.5", "usd") == "0.5000"
    assert format_value("-0.00001234", "usd") == "-0.00001234"
    assert format_value("0", "usd") == "0"
    assert format_value("0.000001634846391", "usd") == "0.000001635"
    assert format_value("1", "usd") == "1.00"
    assert format_value("999", "usd") == "999.00"
    assert format_value("2.5", "usd") == "2.50"


def test_missing_placeholder_target_raises() -> None:
    payload = _memo().model_dump(mode="json", by_alias=True)
    payload["lines"][0]["claim_id"] = "c9"

    with pytest.raises(RenderError):
        display(Memo.model_validate(payload))

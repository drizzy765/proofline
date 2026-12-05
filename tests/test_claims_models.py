"""Memo schema checks. These tests do not import the network clients."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from proofline.claims.models import Memo


def _memo(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "schema": "proofline.memo/v1",
        "report_id": "report-1",
        "run_id": "run-1",
        "created_at": "2026-12-05T00:00:00Z",
        "input": {"kind": "solana_mint", "raw": "mint"},
        "resolution": {"status": "mint_given", "search_receipt_id": None, "candidates": []},
        "subject": {"type": "solana_mint", "id": "mint"},
        "model": {"name": "hand-built", "provider": "proofline"},
        "lines": [
            {
                "line_id": "security_flag",
                "status": "bound",
                "claim_id": None,
                "entity_id": "e1",
            }
        ],
        "claims": [],
        "entities": [
            {
                "entity_id": "e1",
                "name": "unknown",
                "subject": {"type": "solana_mint", "id": "mint"},
                "binding": {
                    "kind": "receipt",
                    "receipt_id": "run-1:0",
                    "field_path": "/data/attributes/is_honeypot",
                },
            }
        ],
        "unavailable": [],
    }
    body.update(overrides)
    return body


def test_security_entity_line_validates() -> None:
    memo = Memo.model_validate(_memo())

    assert memo.schema_version == "proofline.memo/v1"
    assert memo.lines[0].entity_id == "e1"
    assert memo.lines[0].claim_id is None


def test_extra_field_is_rejected() -> None:
    payload = _memo()
    payload["note"] = "extra"

    with pytest.raises(ValidationError):
        Memo.model_validate(payload)


def test_non_decimal_value_is_rejected() -> None:
    payload = _memo()
    payload["claims"] = [
        {
            "claim_id": "c1",
            "metric": "price_usd",
            "value": "1e2",
            "unit": "usd",
            "subject": {"type": "solana_mint", "id": "mint"},
            "as_of": "2026-12-05T00:00:00Z",
            "binding": {"kind": "receipt", "receipt_id": "run-1:0", "field_path": "/price"},
        }
    ]

    with pytest.raises(ValidationError):
        Memo.model_validate(payload)


def test_duplicate_claim_id_is_rejected() -> None:
    claim = {
        "claim_id": "c1",
        "metric": "price_usd",
        "value": "1",
        "unit": "usd",
        "subject": {"type": "solana_mint", "id": "mint"},
        "as_of": "2026-12-05T00:00:00Z",
        "binding": {"kind": "receipt", "receipt_id": "run-1:0", "field_path": "/price"},
    }
    payload = _memo()
    payload["claims"] = [claim, dict(claim)]

    with pytest.raises(ValidationError, match="duplicate claim_id"):
        Memo.model_validate(payload)


def test_ambiguous_memo_rejects_a_claim() -> None:
    payload = _memo(
        resolution={"status": "ambiguous", "search_receipt_id": None, "candidates": []},
        subject=None,
        lines=[],
        entities=[],
        claims=[
            {
                "claim_id": "c1",
                "metric": "price_usd",
                "value": "1",
                "unit": "usd",
                "subject": {"type": "solana_mint", "id": "mint"},
                "as_of": "2026-12-05T00:00:00Z",
                "binding": {"kind": "receipt", "receipt_id": "run-1:0", "field_path": "/price"},
            }
        ],
    )

    with pytest.raises(ValidationError, match="no claims"):
        Memo.model_validate(payload)


def test_line_cannot_carry_a_claim_and_an_entity() -> None:
    payload = _memo()
    payload["lines"] = [
        {"line_id": "security_flag", "status": "bound", "claim_id": "c1", "entity_id": "e1"}
    ]

    with pytest.raises(ValidationError, match="both"):
        Memo.model_validate(payload)

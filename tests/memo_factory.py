"""Synthetic memo, ledger, and catalog for firewall tests. Not a recorded fixture."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from proofline.canonical import canonical_json, sha256_hex
from proofline.claims.models import Memo
from proofline.coingecko.catalog import Catalog
from proofline.ledger.models import ReceiptDraft, Subject
from proofline.ledger.store import Ledger
from proofline.verifier.tolerances import MetricTolerance, load_tolerances

STAMP = "2026-12-05T00:00:00Z"
NOW = datetime(2026, 12, 5, tzinfo=UTC)
MINT = Subject(type="solana_mint", id="mint")


def make_world(tmp_path: Path) -> tuple[Memo, Ledger, Catalog, dict[str, MetricTolerance], datetime]:
    """Return a memo that passes the firewall at ``NOW``."""
    body = {
        "address": "mint",
        "price": "10",
        "mcap": "20",
        "fdv": "30",
        "pools": [{"reserve": "5", "address": "poolA"}],
        "holders": [{"percentage": "40"}],
        "as_of": STAMP,
        "honeypot": "no",
    }
    encoded = canonical_json(body)
    ledger = Ledger(tmp_path / "ledger.sqlite")
    ledger.append(
        ReceiptDraft(
            run_id="run-1",
            source="rest",
            endpoint_key="synth",
            method="GET",
            url_path="/synth",
            params={},
            subject=MINT,
            plan="analyst",
            fetched_at=STAMP,
            latency_ms=0,
            http_status=200,
            response_sha256=sha256_hex(encoded),
            response_bytes=len(encoded),
            provider_timestamp=None,
            error=None,
        ),
        body_json=encoded.decode("utf-8"),
    )
    memo = Memo.model_validate(
        {
            "schema": "proofline.memo/v1",
            "report_id": "report-1",
            "run_id": "run-1",
            "created_at": STAMP,
            "input": {"kind": "solana_mint", "raw": "mint"},
            "resolution": {"status": "mint_given"},
            "subject": {"type": "solana_mint", "id": "mint"},
            "model": {"name": "hand-built", "provider": "proofline"},
            "lines": [
                {"line_id": "price_usd", "status": "bound", "claim_id": "c1"},
                {"line_id": "market_cap_usd", "status": "bound", "claim_id": "c2"},
                {"line_id": "fdv_usd", "status": "bound", "claim_id": "c3"},
                {"line_id": "pool_liquidity_usd", "status": "bound", "claim_id": "c4"},
                {"line_id": "top_holder_concentration", "status": "bound", "claim_id": "c5"},
                {"line_id": "security_flag", "status": "bound", "entity_id": "e1"},
            ],
            "claims": [
                _field("c1", "price_usd", "10", "usd", "/price"),
                _field("c2", "market_cap_usd", "20", "usd", "/mcap"),
                _field("c3", "fdv_usd", "30", "usd", "/fdv"),
                _field(
                    "c4",
                    "pool_liquidity_usd",
                    "5",
                    "usd",
                    "/pools/0/reserve",
                    subject={"type": "solana_pool", "id": "poolA"},
                ),
                _field(
                    "c6",
                    "holder_share_pct",
                    "40",
                    "percent",
                    "/holders/0/percentage",
                ),
                {
                    "claim_id": "c5",
                    "metric": "top_n_share_pct",
                    "value": "40",
                    "unit": "percent",
                    "subject": {"type": "solana_mint", "id": "mint"},
                    "as_of": STAMP,
                    "binding": {
                        "kind": "calc",
                        "fn": "top_n_share",
                        "fn_version": "v1",
                        "inputs": ["c6"],
                        "roles": ["share"],
                        "n": 1,
                    },
                },
            ],
            "entities": [
                {
                    "entity_id": "e1",
                    "name": "no",
                    "subject": {"type": "solana_mint", "id": "mint"},
                    "binding": {
                        "kind": "receipt",
                        "receipt_id": "run-1:0",
                        "field_path": "/honeypot",
                    },
                }
            ],
        }
    )
    return memo, ledger, _catalog(), load_tolerances(), NOW


def _field(
    claim_id: str,
    metric: str,
    value: str,
    unit: str,
    path: str,
    subject: dict[str, str] | None = None,
) -> dict[str, object]:
    return {
        "claim_id": claim_id,
        "metric": metric,
        "value": value,
        "unit": unit,
        "subject": subject or {"type": "solana_mint", "id": "mint"},
        "as_of": STAMP,
        "binding": {"kind": "receipt", "receipt_id": "run-1:0", "field_path": path},
    }


def _catalog() -> Catalog:
    shared = {
        "conversion": "identity",
        "live": True,
        "binding": "claim",
        "value_type": "numeric_string",
    }
    rows = [
        {**shared, "endpoint_key": "synth", "path": "/price", "metric": "price_usd", "unit": "usd",
         "subject_type": "solana_mint", "subject_echo_path": "/address"},
        {**shared, "endpoint_key": "synth", "path": "/mcap", "metric": "market_cap_usd", "unit": "usd",
         "subject_type": "solana_mint", "subject_echo_path": "/address"},
        {**shared, "endpoint_key": "synth", "path": "/fdv", "metric": "fdv_usd", "unit": "usd",
         "subject_type": "solana_mint", "subject_echo_path": "/address"},
        {**shared, "endpoint_key": "synth", "path": "/pools/{index}/reserve", "metric": "pool_liquidity_usd",
         "unit": "usd", "subject_type": "solana_pool", "subject_echo_path": "/pools/{index}/address"},
        {**shared, "endpoint_key": "synth", "path": "/holders/{index}/percentage", "metric": "holder_share_pct",
         "unit": "percent", "subject_type": "solana_mint", "provider_timestamp_path": "/as_of"},
        {
            "endpoint_key": "synth",
            "path": "/honeypot",
            "metric": "is_honeypot",
            "unit": "enum",
            "value_type": "enum",
            "conversion": "identity",
            "subject_type": "solana_mint",
            "subject_echo_path": "/address",
            "live": True,
            "binding": "entity",
            "labels": {"no": "no"},
        },
    ]
    return Catalog.model_validate({"version": 1, "entries": rows})

"""Catalog rows copied from the Bonk recordings."""

from __future__ import annotations

from pathlib import Path

import pytest

from proofline.coingecko.catalog import Catalog, CatalogError, load_catalog, recordings_cover

_ROOT = Path(__file__).resolve().parents[1]
_RECORDED = _ROOT / "tests" / "fixtures" / "recorded"


def test_catalog_has_the_six_cited_paths() -> None:
    catalog = load_catalog()
    paths = {(entry.endpoint_key, entry.path) for entry in catalog.entries}

    assert len(catalog.entries) == 6
    assert ("onchain_token", "/data/attributes/price_usd") in paths
    assert ("onchain_token", "/data/attributes/market_cap_usd") in paths
    assert ("onchain_token", "/data/attributes/fdv_usd") in paths
    assert ("onchain_token_pools", "/data/{index}/attributes/reserve_in_usd") in paths
    assert ("onchain_top_holders", "/data/attributes/holders/{index}/percentage") in paths
    assert ("onchain_token_info", "/data/attributes/is_honeypot") in paths
    market_cap = next(entry for entry in catalog.entries if entry.metric == "market_cap_usd")
    fdv = next(entry for entry in catalog.entries if entry.metric == "fdv_usd")
    assert market_cap.path != fdv.path
    holder = next(entry for entry in catalog.entries if entry.metric == "holder_share_pct")
    assert holder.conversion == "identity"
    honeypot = next(entry for entry in catalog.entries if entry.metric == "is_honeypot")
    assert honeypot.binding == "entity"
    assert honeypot.labels == {"unknown": "unknown"}


def test_recordings_contain_every_catalog_path() -> None:
    recordings_cover(load_catalog(), _RECORDED)


def test_unknown_pointer_is_rejected() -> None:
    catalog = load_catalog()
    payload = catalog.model_dump()
    payload["entries"].append(
        {
            "endpoint_key": "onchain_token",
            "path": "/data/attributes/not_a_recorded_field",
            "metric": "price_usd",
            "unit": "usd",
            "value_type": "numeric_string",
            "conversion": "identity",
            "subject_type": "solana_mint",
            "live": True,
            "binding": "claim",
        }
    )

    with pytest.raises(CatalogError, match="missing path"):
        recordings_cover(Catalog.model_validate(payload), _RECORDED)


def test_catalog_file_omits_uncited_fields() -> None:
    text = (_ROOT / "data" / "field_catalog.yaml").read_text(encoding="utf-8")

    for word in ("total_supply", "volume_usd", "gt_score", "distribution_percentage"):
        assert word not in text

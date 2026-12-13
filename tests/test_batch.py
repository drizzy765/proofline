"""Batch table: up to ten recorded memos, unbound cells stay unavailable."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from proofline.api.app import create_app
from proofline.api.recorded import unique_mint_count
from proofline.claims.models import UNAVAILABLE_TEXT

_BUNDLES = Path(__file__).resolve().parents[1] / "examples" / "bundles"


def test_batch_default_is_ten_unique_anchored_memos() -> None:
    response = TestClient(create_app(_BUNDLES)).get("/api/batch")
    assert response.status_code == 200
    body = response.json()
    assert body["kind"] == "batch"
    assert len(body["rows"]) == unique_mint_count() == 10
    for row in body["rows"]:
        assert row["kind"] == "memo"
        assert row["share_path"].startswith("/r/")
        assert row["verdict"] == "anchored"
        assert row["price"] != "-"
        assert row["price"] != "N/A"
        assert row["mcap"] != "-"
        assert row["liq_mcap"] != "-"
        assert row["top10"] != "-"
        assert row["age"]
        for key in ("price", "mcap", "liq_mcap", "top10"):
            assert row[key] != "0"
            assert row[key] != "N/A"


def test_batch_flags_liq_mcap_above_100() -> None:
    response = TestClient(create_app(_BUNDLES)).get("/api/batch")
    rows = response.json()["rows"]
    sfler = next(row for row in rows if row["token"] == "SLERF")
    assert sfler["liq_mcap"].startswith("—")
    assert "reserve exceeds market cap" in sfler["liq_mcap"]
    assert "quote asset" in sfler["liq_mcap"]


def test_batch_unknown_mint_is_200_with_help_and_unbound_cells() -> None:
    response = TestClient(create_app(_BUNDLES)).get(
        "/api/batch",
        params={"q": "notarecordedmintxyz"},
    )
    assert response.status_code == 200
    rows = response.json()["rows"]
    assert len(rows) == 1
    row = rows[0]
    assert row["kind"] == "unknown"
    assert "Replay has" in row["message"]
    assert row["share_path"] is None
    assert row["price"] == UNAVAILABLE_TEXT
    assert row["mcap"] == UNAVAILABLE_TEXT
    assert row["liq_mcap"] == UNAVAILABLE_TEXT
    assert row["top10"] == UNAVAILABLE_TEXT


def test_batch_caps_at_ten_and_resolves_bonk_ticker() -> None:
    queries = ["bonk"] + [f"notarecordedmint{i}" for i in range(12)]
    response = TestClient(create_app(_BUNDLES)).get(
        "/api/batch",
        params={"q": "\n".join(queries)},
    )
    assert response.status_code == 200
    rows = response.json()["rows"]
    assert len(rows) == 10
    assert rows[0]["kind"] == "memo"
    assert rows[0]["share_path"] == "/r/hand-built"
    assert rows[1]["kind"] == "unknown"


def test_batch_html_lists_ten_and_links_each_memo() -> None:
    response = TestClient(create_app(_BUNDLES)).get("/batch")
    assert response.status_code == 200
    text = response.text
    assert "Ten recorded memos" in text or "batch" in text.lower()
    assert "/r/hand-built" in text
    assert "Bonk" in text
    assert "POPCAT" in text
    assert "not available from CoinGecko" in text
    assert "Price" in text
    assert "liq/mcap" in text

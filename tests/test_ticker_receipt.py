"""Ticker search receipt on replay, and recorded ambiguous stop."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from proofline.api.app import create_app

_BUNDLES = Path(__file__).resolve().parents[1] / "examples" / "bundles"


def test_replay_bonk_shows_search_receipt() -> None:
    client = TestClient(create_app(_BUNDLES))
    created = client.post(
        "/api/reports",
        json={"query": "bonk", "mode": "replay"},
        headers={"Accept": "application/json"},
    )
    assert created.status_code == 200
    body = created.json()
    assert body["kind"] == "memo"
    assert body["via"] == "bonk"
    assert body["ticker_receipt"]["title"] == "resolved via CoinGecko search"
    assert body["ticker_receipt"]["query"] == "bonk"
    assert body["ticker_receipt"]["chosen_id"] == "bonk"
    assert body["ticker_receipt"]["candidate_count"] >= 1
    assert body["ticker_receipt"]["endpoint_key"] == "search"
    assert body["ticker_receipt"]["field_path"].startswith("/coins")
    page = client.get("/r/hand-built", params={"via": "bonk"})
    assert page.status_code == 200
    assert "resolved via CoinGecko search" in page.text
    assert "chosen id" in page.text
    json_page = client.get("/api/reports/hand-built", params={"via": "bonk"}).json()
    assert json_page["ticker_receipt"]["chosen_id"] == "bonk"


def test_replay_mint_has_no_ticker_receipt() -> None:
    client = TestClient(create_app(_BUNDLES))
    page = client.get("/r/hand-built")
    assert page.status_code == 200
    assert "resolved via CoinGecko search" not in page.text
    payload = client.get("/api/reports/hand-built").json()
    assert payload.get("ticker_receipt") is None


def test_replay_ambiguous_ticker_lists_candidates_and_no_memo() -> None:
    client = TestClient(create_app(_BUNDLES))
    response = client.post(
        "/api/reports",
        json={"query": "sol", "mode": "replay"},
        headers={"Accept": "application/json"},
    )
    assert response.status_code == 409
    body = response.json()
    assert body["kind"] == "ambiguous"
    assert len(body["candidates"]) > 1
    names = {row["name"] for row in body["candidates"]}
    assert "Solana" in names
    html = client.post("/", data={"query": "sol", "mode": "replay"})
    assert html.status_code == 409
    assert "Ambiguous ticker" in html.text
    assert "No memo and no market figures" in html.text
    assert "Price" not in html.text

"""Recorded replay catalog: ten distinct mints, six bound rows each."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from proofline.api.app import create_app
from proofline.api.recorded import (
    RECORDED_MEMOS,
    replay_help,
    resolve_recorded,
    unique_mint_count,
    unique_mints,
)
from proofline.api.report_page import find_bundle_path
from proofline.claims.models import LINE_IDS

_BUNDLES = Path(__file__).resolve().parents[1] / "examples" / "bundles"
_LABELS = (
    "Price",
    "Market cap",
    "FDV",
    "Best-pool liquidity",
    "Top-holder concentration",
    "Security flag",
)


def test_ten_unique_mints() -> None:
    assert unique_mint_count() == 10
    mints = [memo["mint"] for memo in unique_mints()]
    assert len(mints) == len(set(mints))
    assert "POPCAT" in replay_help()
    assert "PONKE" in replay_help()


def test_each_recorded_mint_and_ticker_resolves() -> None:
    for memo in unique_mints():
        by_mint = resolve_recorded(memo["mint"])
        assert by_mint is not None
        assert by_mint["report_id"] == memo["report_id"]
        for ticker in memo["tickers"]:
            found = resolve_recorded(ticker)
            assert found is not None
            assert found["mint"] == memo["mint"]
            assert resolve_recorded(ticker.upper()) is not None


def test_each_recorded_bundle_has_six_bound_lines() -> None:
    for memo in RECORDED_MEMOS:
        path = find_bundle_path(memo["report_id"], _BUNDLES)
        document = json.loads(path.read_text(encoding="utf-8"))
        report = document["report"]
        lines = report["lines"]
        assert [line["line_id"] for line in lines] == list(LINE_IDS)
        assert all(line["status"] == "bound" for line in lines)
        assert report["unavailable"] == []
        anchor = document["anchor"]
        assert isinstance(anchor["signature"], str) and anchor["signature"]
        assert document["bundle_hash"]


def test_replay_and_report_pages_cover_every_recorded_mint() -> None:
    client = TestClient(create_app(_BUNDLES))
    for memo in unique_mints():
        replay = client.post(
            "/",
            data={"query": memo["mint"], "mode": "replay"},
            follow_redirects=False,
        )
        assert replay.status_code == 303
        assert replay.headers["location"] == f"/r/{memo['report_id']}"
        page = client.get(f"/r/{memo['report_id']}")
        assert page.status_code == 200
        for label in _LABELS:
            assert label in page.text
        payload = client.get(f"/api/reports/{memo['report_id']}").json()
        assert [line["line_id"] for line in payload["report"]["lines"]] == list(LINE_IDS)

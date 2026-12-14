"""The report page and receipt fragments. No CoinGecko or Solana call."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from proofline.api.app import create_app
from proofline.api.report_page import VERIFIED_SENTENCE, load_report
from proofline.coingecko.catalog import load_catalog

_ROOT = Path(__file__).resolve().parents[1]
_BUNDLE = _ROOT / "examples" / "bundles" / "bonk-2026-12-05.json"
_FORBIDDEN = ("partner", "collaboration", "recommends", "endorsed")


def test_report_page_shows_the_sentence_and_attribution() -> None:
    before = _BUNDLE.read_bytes()
    client = TestClient(create_app(_BUNDLE.parent))
    response = client.get("/r/hand-built")
    assert response.status_code == 200
    assert VERIFIED_SENTENCE in response.text
    assert 'href="https://www.coingecko.com/"' in response.text
    assert "Data powered by" in response.text
    for word in _FORBIDDEN:
        assert word not in response.text.lower()
    for line_id in (
        "price_usd",
        "market_cap_usd",
        "fdv_usd",
        "pool_liquidity_usd",
        "top_holder_concentration",
        "security_flag",
    ):
        assert f'id="line-{line_id}"' in response.text
    assert 'href="/r/hand-built/bundle.json"' in response.text
    assert (
        "proofline verify examples/bundles/bonk-2026-12-05.json --cluster mainnet-beta" in response.text
    )
    assert 'id="share-path"' in response.text
    assert "> /r/hand-built<" in response.text or ">/r/hand-built<" in response.text
    assert "Check freshness" not in response.text
    assert "Freshness is a separate refetch and is not performed here." in response.text
    created = json.loads(_BUNDLE.read_text(encoding="utf-8"))["report"]["created_at"]
    assert f'datetime="{created}"' in response.text
    assert "5 Dec 2026, 13:24 UTC" in response.text
    assert "Recorded 2026-12-05T" not in response.text
    assert _BUNDLE.read_bytes() == before


def test_refreshed_memo_shows_disclosure_and_original_link() -> None:
    client = TestClient(create_app(_BUNDLE.parent))
    response = client.get("/r/01a26f82-3781-78d5-bce3-bc7c13e4d913")
    assert response.status_code == 200
    assert "Re-read 13 Dec 2026, 13:05 UTC" in response.text
    assert "price +" in response.text
    assert 'href="/r/hand-built"' in response.text
    assert "Original recorded memo" in response.text
    assert "Freshness is a separate refetch and is not performed here." not in response.text


def test_each_bound_line_opens_its_receipt() -> None:
    before = _BUNDLE.read_bytes()
    view = load_report("hand-built", _BUNDLE.parent, load_catalog())
    client = TestClient(create_app(_BUNDLE.parent))
    for line in view.lines:
        if line.status != "bound":
            continue
        response = client.get(f"/r/hand-built/lines/{line.line_id}")
        assert response.status_code == 200
        if line.kind == "calc":
            assert "top_n_share" in response.text
            assert ">v1<" in response.text or "Version v1" in response.text
            for item in line.inputs:
                assert item.receipt_id in response.text
                assert item.endpoint_key in response.text
                assert item.field_path in response.text
                assert item.unit in response.text
                assert item.subject_id in response.text
                assert item.as_of in response.text
            continue
        detail = line.receipt
        assert detail is not None
        assert detail.endpoint_key in response.text
        assert detail.field_path in response.text
        assert detail.unit in response.text
        assert detail.subject_id in response.text
        assert detail.as_of in response.text
    assert _BUNDLE.read_bytes() == before


def test_missing_report_has_no_figures() -> None:
    response = TestClient(create_app(_BUNDLE.parent)).get("/r/missing")
    assert response.status_code == 404
    assert "No report with that id." in response.text
    assert VERIFIED_SENTENCE not in response.text


def test_unavailable_line_is_rendered_from_a_copy(tmp_path: Path) -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    document["report"]["lines"][0]["status"] = "unavailable"
    document["report"]["lines"][0]["claim_id"] = None
    document["report"]["unavailable"] = [
        {"line_id": "price_usd", "text": "not available from CoinGecko"}
    ]
    (tmp_path / "bonk-2026-12-05.json").write_text(json.dumps(document), encoding="utf-8")
    response = TestClient(create_app(tmp_path)).get("/r/hand-built")
    assert response.status_code == 200
    assert "not available from CoinGecko" in response.text
    assert 'id="line-price_usd"' in response.text
    price_row = response.text.split('id="line-price_usd"', 1)[1].split("</li>", 1)[0]
    assert "<button" not in price_row


def test_a_wrong_unavailable_sentence_is_not_shown(tmp_path: Path) -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    document["report"]["lines"][0]["status"] = "unavailable"
    document["report"]["lines"][0]["claim_id"] = None
    document["report"]["unavailable"] = [
        {"line_id": "price_usd", "text": "estimated from nearby pools"}
    ]
    (tmp_path / "bonk-2026-12-05.json").write_text(json.dumps(document), encoding="utf-8")
    response = TestClient(create_app(tmp_path)).get("/r/hand-built")
    assert response.status_code == 422
    assert response.text == "report cannot be shown"
    assert "estimated from nearby pools" not in response.text

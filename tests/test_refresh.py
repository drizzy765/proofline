"""Refresh writes a new bundle and never mutates the source."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from proofline.canonical import canonical_json, loads
from proofline.claims.models import UNAVAILABLE_TEXT
from proofline.coingecko.record import mint_calls
from proofline.config import load_settings
from proofline.refresh import (
    attach_freshness,
    disclosure_text,
    freshness_record,
    percent_delta,
)
from proofline.report_run import ReportError, run_refresh
from proofline.verifier.verify import verify as verify_bundle

_ROOT = Path(__file__).resolve().parents[1]
_SOURCE = _ROOT / "examples" / "bundles" / "bonk-2026-12-05.json"
_RECORDED = _ROOT / "tests" / "fixtures" / "recorded"
_MINT = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
_FAKE_KEY = "test-key-not-real"
_NOW = datetime(2026, 12, 5, 13, 24, 50, tzinfo=UTC)


class _RecordedMint:
    def __init__(self) -> None:
        self._by_path: dict[str, bytes] = {}
        for endpoint_key, _path_params, _query in mint_calls(_MINT):
            document = loads(
                (_RECORDED / f"{_MINT}-{endpoint_key}.json").read_text(encoding="utf-8")
            )
            assert isinstance(document, dict)
            path = document["url_path"]
            body = document["body"]
            assert isinstance(path, str)
            self._by_path[path] = canonical_json(body)

    def send(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        query: dict[str, str],
    ) -> tuple[int, bytes]:
        path = url.split("/api/v3", 1)[1]
        if path not in self._by_path:
            raise RuntimeError("unexpected path")
        return 200, self._by_path[path]


class _Down:
    def send(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        query: dict[str, str],
    ) -> tuple[int, bytes]:
        raise RuntimeError("down")


def _settings():
    return load_settings(_env_file=None, coingecko_api_key=_FAKE_KEY, coingecko_plan="analyst")


def test_percent_delta_one_decimal_and_unicode_minus() -> None:
    assert percent_delta(Decimal(100), Decimal("100.4")) == "+0.4%"
    assert percent_delta(Decimal(100), Decimal("96.8")) == "\u22123.2%"
    assert percent_delta(Decimal(100), Decimal(100)) == "unchanged"
    assert percent_delta(Decimal(0), Decimal(1)) == UNAVAILABLE_TEXT


def test_disclosure_text_lists_deltas() -> None:
    record = {
        "refreshed_at": "2026-12-13T09:12:00Z",
        "claims": [
            {"label": "price", "delta": "+0.4%"},
            {"label": "mcap", "delta": "+1.1%"},
            {"label": "liquidity", "delta": "\u22123.2%"},
            {"label": "holder concentration", "delta": "unchanged"},
        ],
    }
    text = disclosure_text(record)
    assert text.startswith("Re-read 13 Dec 2026, 09:12 UTC · ")
    assert "price +0.4%" in text
    assert "mcap +1.1%" in text
    assert "liquidity \u22123.2%" in text
    assert "holder concentration unchanged" in text


def test_missing_new_claim_is_unbound_sentence() -> None:
    source = json.loads(_SOURCE.read_text(encoding="utf-8"))
    record = freshness_record(source, None, refreshed_at="2026-12-13T09:12:00Z")
    assert all(row["delta"] == UNAVAILABLE_TEXT for row in record["claims"])
    assert UNAVAILABLE_TEXT in disclosure_text(record)


def test_attach_freshness_is_inside_the_hash() -> None:
    source = json.loads(_SOURCE.read_text(encoding="utf-8"))
    record = freshness_record(source, None, refreshed_at="2026-12-13T09:12:00Z")
    attached = attach_freshness(source, record)
    assert attached["freshness"] == record
    assert attached["bundle_hash"] != source["bundle_hash"]
    recomputed = verify_bundle(attached, offline=True)
    assert recomputed.steps[1].id == "V2"
    assert recomputed.steps[1].status == "ok"


def test_refresh_writes_new_bundle_and_leaves_source(tmp_path: Path) -> None:
    before = _SOURCE.read_bytes()
    outcome = run_refresh(
        _SOURCE,
        out=tmp_path / "fresh.json",
        do_anchor=False,
        transport=_RecordedMint(),
        settings=_settings(),
        now=_NOW,
        bundles_dir=tmp_path,
    )
    assert outcome.kind == "memo"
    assert outcome.path == tmp_path / "fresh.json"
    assert _SOURCE.read_bytes() == before
    document = json.loads((tmp_path / "fresh.json").read_text(encoding="utf-8"))
    assert document["freshness"]["source_bundle_id"] == "hand-built"
    assert document["freshness"]["source_bundle_hash"] == json.loads(before)["bundle_hash"]
    text = disclosure_text(document["freshness"])
    assert text.startswith("Re-read 5 Dec 2026, 13:24 UTC")
    assert UNAVAILABLE_TEXT not in text
    offline = verify_bundle(document, offline=True)
    assert offline.steps[0].status == "ok"
    assert offline.steps[1].status == "ok"
    assert offline.steps[2].status == "ok"
    assert offline.steps[3].status == "ok"
    original = verify_bundle(json.loads(before), offline=True)
    assert original.steps[1].status == "ok"
    assert _FAKE_KEY not in (tmp_path / "fresh.json").read_text(encoding="utf-8")


def test_recorded_refresh_bundle_discloses_and_keeps_source() -> None:
    path = _ROOT / "examples" / "bundles" / "01a26f82-3781-78d5-bce3-bc7c13e4d913.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    record = document["freshness"]
    assert record["source_bundle_id"] == "hand-built"
    text = disclosure_text(record)
    assert text.startswith("Re-read 13 Dec 2026, 13:05 UTC")
    assert "price +" in text
    assert UNAVAILABLE_TEXT not in text
    source = json.loads(_SOURCE.read_text(encoding="utf-8"))
    assert record["source_bundle_hash"] == source["bundle_hash"]
    assert document["bundle_hash"] != source["bundle_hash"]
    assert verify_bundle(document, offline=True).steps[1].status == "ok"
    assert verify_bundle(source, offline=True).steps[1].status == "ok"


def test_refresh_failure_leaves_source(tmp_path: Path) -> None:
    before = _SOURCE.read_bytes()
    with pytest.raises(ReportError, match="CoinGecko call failed"):
        run_refresh(
            _SOURCE,
            out=tmp_path / "fresh.json",
            do_anchor=False,
            transport=_Down(),
            settings=_settings(),
            now=_NOW,
            bundles_dir=tmp_path,
        )
    assert _SOURCE.read_bytes() == before
    assert not (tmp_path / "fresh.json").exists()

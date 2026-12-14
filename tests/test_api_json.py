"""JSON API for the Next.js app. HTML routes stay unchanged."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from proofline.api.app import create_app
from proofline.api.report_page import VERIFIED_SENTENCE
from proofline.paths import RECORDED_MINT
from proofline.solana.rpc import RpcError

_ROOT = Path(__file__).resolve().parents[1]
_BUNDLE = _ROOT / "examples" / "bundles" / "bonk-2026-12-05.json"
_TX = _ROOT / "tests" / "fixtures" / "solana" / "mainnet-memo-tx.json"
_JSON = {"Accept": "application/json"}


class _Replay:
    def __init__(self, result: object) -> None:
        self._result = result
        self.calls = 0

    def call(self, method: str, params: list[object]) -> object:
        self.calls += 1
        if method != "getTransaction":
            raise RpcError("rpc request failed")
        return self._result


def test_meta_is_json() -> None:
    response = TestClient(create_app(_BUNDLE.parent, tamper_enabled=True)).get("/api/meta")
    assert response.status_code == 200
    payload = response.json()
    assert payload["recorded_id"] == "hand-built"
    assert payload["recorded_mint"] == RECORDED_MINT
    assert payload["recorded_count"] == 10
    assert len(payload["recorded"]) == 10
    assert len(payload["recorded_groups"]) == 10
    assert all(row["name"] != "Bonk re-read" for row in payload["recorded"])
    bonk = next(
        group for group in payload["recorded_groups"] if group["mint"] == RECORDED_MINT
    )
    assert bonk["read_count"] == 2
    assert all(group["name"] != "Bonk re-read" for group in payload["recorded_groups"])
    assert payload["sentence"] == VERIFIED_SENTENCE
    assert payload["tamper_enabled"] is True
    assert payload["attribution_url"] == "https://www.coingecko.com/"
    assert RECORDED_MINT.lower() in payload["live_free"]
    assert "bonk" in payload["live_free"]


def test_report_json_has_lines_and_no_html() -> None:
    response = TestClient(create_app(_BUNDLE.parent)).get("/api/reports/hand-built")
    assert response.status_code == 200
    payload = response.json()
    assert payload["kind"] == "memo"
    assert payload["sentence"] == VERIFIED_SENTENCE
    assert payload["share_path"] == "/r/hand-built"
    assert payload["bundle_href"] == "/r/hand-built/bundle.json"
    assert payload["report"]["created_at"] == "2026-12-05T13:24:50Z"
    assert payload["recorded_at_text"].startswith("5 Dec 2026, 13:24 UTC")
    assert "2026-12-05T13:24:50Z" not in payload["recorded_at_text"]
    ids = [line["line_id"] for line in payload["report"]["lines"]]
    assert ids == [
        "price_usd",
        "market_cap_usd",
        "fdv_usd",
        "pool_liquidity_usd",
        "top_holder_concentration",
        "security_flag",
    ]
    assert "<html" not in response.text.lower()


def test_report_json_missing_is_404() -> None:
    response = TestClient(create_app(_BUNDLE.parent)).get("/api/reports/no-such")
    assert response.status_code == 404
    assert response.json()["kind"] == "missing"


def test_line_receipt_json() -> None:
    response = TestClient(create_app(_BUNDLE.parent)).get("/api/reports/hand-built/lines/price_usd")
    assert response.status_code == 200
    payload = response.json()
    assert payload["kind"] == "receipt"
    assert payload["line"]["line_id"] == "price_usd"
    assert payload["line"]["receipt"]["endpoint_key"] == "onchain_token"
    assert payload["line"]["receipt"]["field_path"] == "/data/attributes/price_usd"


def test_freshness_json_is_not_verified() -> None:
    response = TestClient(create_app(_BUNDLE.parent)).post(
        "/api/reports/hand-built/freshness",
        headers=_JSON,
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["kind"] == "freshness"
    assert VERIFIED_SENTENCE not in response.text
    assert all(row["status"] == "not_checked" for row in payload["claims"])


def test_check_chain_json_is_verified() -> None:
    tx = json.loads(_TX.read_text(encoding="utf-8"))
    replay = _Replay(tx["transaction"])
    client = TestClient(create_app(_BUNDLE.parent, rpc=replay))
    response = client.post(
        "/api/proof/verify",
        json={"report_id": "hand-built"},
        headers=_JSON,
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "VERIFIED"
    assert [step["id"] for step in payload["steps"]] == ["V1", "V2", "V3", "V4", "V5"]
    assert replay.calls == 1


def test_check_chain_second_call_is_cached() -> None:
    tx = json.loads(_TX.read_text(encoding="utf-8"))
    replay = _Replay(tx["transaction"])
    client = TestClient(create_app(_BUNDLE.parent, rpc=replay))
    first = client.post(
        "/api/proof/verify",
        json={"report_id": "hand-built"},
        headers=_JSON,
    )
    second = client.post(
        "/api/proof/verify",
        json={"report_id": "hand-built"},
        headers=_JSON,
    )
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["status"] == "VERIFIED"
    assert second.json()["status"] == "VERIFIED"
    assert first.json()["readback"]["cached"] is False
    assert second.json()["readback"]["cached"] is True
    assert isinstance(second.json()["readback"]["age_seconds"], int)
    assert replay.calls == 1


def test_tamper_json_is_tampered() -> None:
    tx = json.loads(_TX.read_text(encoding="utf-8"))
    replay = _Replay(tx["transaction"])
    client = TestClient(create_app(_BUNDLE.parent, rpc=replay, tamper_enabled=True))
    before = _BUNDLE.read_bytes()
    response = client.post(
        "/api/demo/tamper",
        json={"report_id": "hand-built"},
        headers=_JSON,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "TAMPERED"
    assert _BUNDLE.read_bytes() == before


def test_html_check_chain_still_returns_html() -> None:
    tx = json.loads(_TX.read_text(encoding="utf-8"))
    replay = _Replay(tx["transaction"])
    response = TestClient(create_app(_BUNDLE.parent, rpc=replay)).post(
        "/api/proof/verify",
        json={"report_id": "hand-built"},
    )
    assert response.status_code == 200
    assert "<p>VERIFIED</p>" in response.text


def test_compare_two_saved_memos() -> None:
    response = TestClient(create_app(_BUNDLE.parent)).get(
        "/api/compare",
        params={"a": "hand-built", "b": "hand-built"},
    )
    assert response.status_code == 400
    other = None
    for path in _BUNDLE.parent.glob("*.json"):
        if path.name != "bonk-2026-12-05.json":
            document = json.loads(path.read_text(encoding="utf-8"))
            other = document.get("bundle_id")
            if isinstance(other, str):
                break
    assert isinstance(other, str)
    response = TestClient(create_app(_BUNDLE.parent)).get(
        "/api/compare",
        params={"a": "hand-built", "b": other},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["kind"] == "compare"
    assert payload["a"]["kind"] == "memo"
    assert payload["b"]["kind"] == "memo"
    assert payload["a"]["report"]["report_id"] == "hand-built"
    assert payload["b"]["report"]["report_id"] == other


def test_create_report_json_replay(tmp_path: Path) -> None:
    client = TestClient(create_app(tmp_path))
    response = client.post(
        "/api/reports",
        json={"query": RECORDED_MINT, "mode": "replay"},
        headers=_JSON,
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["kind"] == "memo"
    assert isinstance(payload["report_id"], str)
    assert payload["report_id"] != ""


def test_ambiguous_json_marks_recorded_candidate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from proofline.claims.models import Candidate

    def _candidates(query: str) -> list[Candidate]:
        return [
            Candidate(name="Bonk", symbol="BONK", coin_id="bonk"),
            Candidate(name="Solana", symbol="SOL", coin_id="solana"),
        ]

    monkeypatch.setattr("proofline.api.routes_reports.search_candidates", _candidates)
    client = TestClient(create_app(_BUNDLE.parent))
    response = client.post(
        "/api/reports",
        json={"query": "notarecordedmintxyz", "mode": "replay"},
        headers=_JSON,
    )
    assert response.status_code == 409
    payload = response.json()
    assert payload["kind"] == "ambiguous"
    assert payload["recorded_count"] == 10
    bonk = next(row for row in payload["candidates"] if row["coin_id"] == "bonk")
    assert bonk["recorded"] is True
    assert bonk["report_id"] == "hand-built"
    sol = next(row for row in payload["candidates"] if row["coin_id"] == "solana")
    assert sol["recorded"] is False
    assert sol["report_id"] is None


def test_live_recorded_mint_needs_no_passcode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from proofline.report_run import ReportOutcome

    seen: dict[str, str] = {}

    def _run(raw: str, *, kind: str, **kwargs: object) -> ReportOutcome:
        seen["raw"] = raw
        seen["kind"] = kind
        return ReportOutcome(
            kind="memo", path=None, report_id="live-1", memo=None, blocked=None
        )

    monkeypatch.setattr("proofline.api.routes_reports.run_report", _run)
    client = TestClient(create_app(_BUNDLE.parent, judge_passcode="secret"))
    response = client.post(
        "/api/reports",
        json={"query": RECORDED_MINT, "mode": "live"},
        headers=_JSON,
    )
    assert response.status_code == 200
    assert response.json()["kind"] == "memo"
    assert seen["raw"] == RECORDED_MINT
    assert seen["kind"] == "solana_mint"


def test_live_recorded_ticker_runs_on_its_mint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from proofline.report_run import ReportOutcome

    seen: dict[str, str] = {}

    def _run(raw: str, *, kind: str, **kwargs: object) -> ReportOutcome:
        seen["raw"] = raw
        seen["kind"] = kind
        return ReportOutcome(
            kind="memo", path=None, report_id="live-2", memo=None, blocked=None
        )

    monkeypatch.setattr("proofline.api.routes_reports.run_report", _run)
    client = TestClient(create_app(_BUNDLE.parent, judge_passcode="secret"))
    response = client.post(
        "/api/reports",
        json={"query": "bonk", "mode": "live"},
        headers=_JSON,
    )
    assert response.status_code == 200
    assert seen["raw"] == RECORDED_MINT
    assert seen["kind"] == "solana_mint"


def test_live_other_mint_still_needs_passcode() -> None:
    client = TestClient(create_app(_BUNDLE.parent, judge_passcode="secret"))
    response = client.post(
        "/api/reports",
        json={
            "query": "So11111111111111111111111111111111111111112",
            "mode": "live",
        },
        headers=_JSON,
    )
    assert response.status_code == 400
    assert response.json()["kind"] == "error"
    assert "passcode" in response.json()["error"]


def test_create_report_json_empty_is_error() -> None:
    response = TestClient(create_app(_BUNDLE.parent)).post(
        "/api/reports",
        json={"query": "", "mode": "replay"},
        headers=_JSON,
    )
    assert response.status_code == 400
    assert response.json()["kind"] == "error"


def test_html_compare_page_renders_a_diff() -> None:
    client = TestClient(create_app(_BUNDLE.parent))
    response = client.get(
        "/compare",
        params={"a": "hand-built", "b": "01a2660d-6e70-7a22-9bb1-9c5ede23c4ac"},
    )
    assert response.status_code == 200
    assert "Compare memos" in response.text
    assert 'class="diff-table"' in response.text
    assert "diff-row" in response.text
    assert "rows identical" in response.text
    assert "price_usd" in response.text or "Price" in response.text


def test_compare_no_query_is_200_empty_state() -> None:
    client = TestClient(create_app(_BUNDLE.parent))
    response = client.get("/compare")
    assert response.status_code == 200
    assert "Pick two recorded memos" in response.text


def test_reread_bundle_carries_reread_stamp() -> None:
    response = TestClient(create_app(_BUNDLE.parent)).get(
        "/api/reports/01a26f82-3781-78d5-bce3-bc7c13e4d913"
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["is_reread"] is True
    assert payload["reread_stamp"] == "RE-READ 13 DEC 13:05"
    assert payload["source_report_id"] == "hand-built"


def test_html_compare_missing_is_404() -> None:
    client = TestClient(create_app(_BUNDLE.parent))
    response = client.get("/compare", params={"a": "hand-built", "b": "nope"})
    assert response.status_code == 404
    assert "does not exist" in response.text


def test_cors_allows_localhost() -> None:
    response = TestClient(create_app(_BUNDLE.parent)).options(
        "/api/meta",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_live_json_without_passcode() -> None:
    client = TestClient(create_app(_BUNDLE.parent, judge_passcode="secret"))
    response = client.post(
        "/api/reports",
        json={"query": "So11111111111111111111111111111111111111112", "mode": "live", "passcode": ""},
        headers=_JSON,
    )
    assert response.status_code == 400
    assert response.json()["kind"] == "error"
    assert "passcode" in response.json()["error"]


def test_cors_allows_vercel_preview() -> None:
    response = TestClient(create_app(_BUNDLE.parent)).options(
        "/api/meta",
        headers={
            "Origin": "https://proofline-abc123.vercel.app",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert (
        response.headers.get("access-control-allow-origin") == "https://proofline-abc123.vercel.app"
    )


def test_tamper_off_json_is_error() -> None:
    response = TestClient(create_app(_BUNDLE.parent, tamper_enabled=False)).post(
        "/api/demo/tamper",
        json={"report_id": "hand-built"},
        headers=_JSON,
    )
    assert response.status_code == 404
    assert response.json()["kind"] == "error"


def test_verify_missing_json_is_error() -> None:
    response = TestClient(create_app(_BUNDLE.parent)).post(
        "/api/proof/verify",
        json={"report_id": "no-such"},
        headers=_JSON,
    )
    assert response.status_code == 404
    assert response.json()["kind"] == "error"


def test_freshness_missing_json_is_error() -> None:
    response = TestClient(create_app(_BUNDLE.parent)).post(
        "/api/reports/no-such/freshness",
        headers=_JSON,
    )
    assert response.status_code == 404
    assert response.json()["kind"] == "error"


def test_compare_blocked_is_error(tmp_path: Path) -> None:
    shutil.copy(_BUNDLE, tmp_path / "bonk-2026-12-05.json")
    (tmp_path / "blocked-1.json").write_text(
        '{"blocked": true, "report_id": "blocked-1", "rule": "FW-01",'
        ' "claim_id": "c1", "detail": "template contains a number",'
        ' "claim_value": "9", "receipt_value": "8"}\n',
        encoding="utf-8",
    )
    response = TestClient(create_app(tmp_path)).get(
        "/api/compare",
        params={"a": "hand-built", "b": "blocked-1"},
        headers=_JSON,
    )
    assert response.status_code == 400
    assert response.json()["kind"] == "error"


def test_create_report_json_then_get(tmp_path: Path) -> None:
    client = TestClient(create_app(_BUNDLE.parent))
    created = client.post(
        "/api/reports",
        json={"query": RECORDED_MINT, "mode": "replay"},
        headers=_JSON,
    )
    assert created.status_code == 200
    report_id = created.json()["report_id"]
    assert report_id == "hand-built"
    fetched = client.get(f"/api/reports/{report_id}", headers=_JSON)
    assert fetched.status_code == 200
    assert fetched.json()["kind"] == "memo"
    assert fetched.json()["report"]["report_id"] == report_id


def test_create_report_json_mint_alias(tmp_path: Path) -> None:
    response = TestClient(create_app(tmp_path)).post(
        "/api/reports",
        json={"mint": RECORDED_MINT, "mode": "replay"},
        headers=_JSON,
    )
    assert response.status_code == 200
    assert response.json()["kind"] == "memo"


def test_create_report_rejects_anchor() -> None:
    response = TestClient(create_app(_BUNDLE.parent)).post(
        "/api/reports",
        json={"query": RECORDED_MINT, "mode": "replay", "anchor": "true"},
        headers=_JSON,
    )
    assert response.status_code == 400
    assert response.json()["kind"] == "error"
    assert "anchor" in response.json()["error"]

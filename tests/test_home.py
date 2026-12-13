"""Home form: replay, passcode gate, and attribution."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from proofline.api.app import create_app
from proofline.api.rate_limit import IpRateLimit
from proofline.api.report_page import ATTRIBUTION_TEXT, VERIFIED_SENTENCE
from proofline.paths import RECORDED_MINT

_BUNDLES = Path(__file__).resolve().parents[1] / "examples" / "bundles"


def test_home_shows_replay_and_attribution(tmp_path) -> None:
    response = TestClient(create_app(tmp_path)).get("/")
    assert response.status_code == 200
    assert "Replay recorded data" in response.text
    assert ATTRIBUTION_TEXT in response.text
    assert "Write memo" in response.text
    assert 'href="/r/hand-built"' in response.text
    assert "10 recorded memos" in response.text
    assert "see all" in response.text
    assert "POPCAT" in response.text
    assert "Paste a mint, or pick a recorded memo below." in response.text
    assert "Nothing to bind yet." not in response.text
    assert 'id="passcode-field" hidden' in response.text
    assert "Paste a mint, or pick a recorded memo." in response.text
    assert 'href="/batch"' in response.text
    assert "Ten recorded memos in one table" in response.text


def test_home_recorded_stamp_is_absolute_utc() -> None:
    response = TestClient(create_app(_BUNDLES)).get("/")
    assert response.status_code == 200
    assert "5 Dec 2026, 13:24 UTC" in response.text
    assert 'datetime="2026-12-05T13:24:50Z"' in response.text
    assert "Recorded 2026-12-05T" not in response.text


def test_replay_recorded_mint_redirects(tmp_path) -> None:
    client = TestClient(create_app(_BUNDLES))
    response = client.post(
        "/",
        data={"query": RECORDED_MINT, "mode": "replay"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    location = response.headers["location"]
    assert location.startswith("/r/")
    page = client.get(location)
    assert page.status_code == 200
    assert VERIFIED_SENTENCE in page.text
    assert ATTRIBUTION_TEXT in page.text


def test_replay_ticker_resolves_case_insensitively() -> None:
    client = TestClient(create_app(_BUNDLES))
    for query in ("bonk", "Bonk", "BONK"):
        response = client.post(
            "/",
            data={"query": query, "mode": "replay"},
            follow_redirects=False,
        )
        assert response.status_code == 303
        assert response.headers["location"] == f"/r/hand-built?via={query}"


def test_replay_dogwifhat_mint_resolves() -> None:
    client = TestClient(create_app(_BUNDLES))
    response = client.post(
        "/",
        data={"query": "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm", "mode": "replay"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/r/01a2660d-de1e-7fa3-b630-a26aecb2e507"


def test_replay_unknown_mint_shows_help() -> None:
    client = TestClient(create_app(_BUNDLES))
    response = client.post(
        "/",
        data={"query": "not-a-recorded-mint", "mode": "replay"},
    )
    assert response.status_code == 400
    assert "Bonk" in response.text
    assert "dogwifhat" in response.text
    assert "SLERF" in response.text
    assert "POPCAT" in response.text
    assert "2 reads" in response.text
    assert "Fartcoin · Fartcoin" not in response.text


def test_replay_rate_limit_is_429_with_retry_after() -> None:
    replay_limiter = IpRateLimit(max_events=2, window_s=3600)
    client = TestClient(create_app(_BUNDLES, replay_rate_limit=replay_limiter))
    assert (
        client.post(
            "/", data={"query": "bonk", "mode": "replay"}, follow_redirects=False
        ).status_code
        == 303
    )
    assert (
        client.post(
            "/", data={"query": "slerf", "mode": "replay"}, follow_redirects=False
        ).status_code
        == 303
    )
    response = client.post("/", data={"query": "wif", "mode": "replay"})
    assert response.status_code == 429
    assert "Try again in" in response.text
    assert "replay rate limit" not in response.text
    assert response.headers["retry-after"].isdigit()


def test_live_without_passcode_is_rejected(tmp_path) -> None:
    client = TestClient(create_app(tmp_path, judge_passcode="secret"))
    response = client.post(
        "/api/reports",
        data={"query": "So11111111111111111111111111111111111111112", "mode": "live", "passcode": ""},
    )
    assert response.status_code == 400
    assert "judge passcode" in response.text


def test_live_rate_limit_is_429_with_retry_after(tmp_path) -> None:
    limiter = IpRateLimit(max_events=1, window_s=3600)
    limiter.allow("ip:testclient", time.time())
    client = TestClient(create_app(tmp_path, judge_passcode="secret", rate_limit=limiter))
    response = client.post(
        "/api/reports",
        data={"query": "not-a-mint", "mode": "live", "passcode": "secret"},
    )
    assert response.status_code == 429
    assert "Try again in" in response.text
    assert response.headers["retry-after"].isdigit()


def test_blocks_page_names_fw14() -> None:
    client = TestClient(create_app(_BUNDLES))
    response = client.get("/blocks")
    assert response.status_code == 200
    assert "FW-14" in response.text
    assert "baseline.jsonl" in response.text
    assert "proofline.jsonl" in response.text


def test_blocks_shows_the_artifact_verbatim() -> None:
    client = TestClient(create_app(_BUNDLES))
    api = client.get("/api/blocks").json()
    assert api["blocked"]["rule"] == "FW-14"
    assert api["blocked"]["attempts"] == 3
    assert api["blocked"]["outcome"] == "blocked"
    assert api["baseline"]["text"] != ""
    page = client.get("/blocks").text
    assert '<mark class="unbound"' in page
    assert "10 Dec 2026, 22:36 UTC" in page
    assert "Recorded 2026-12-10T" not in page
    assert "no receipt field, no unit, no as-of time" in page
    assert "raw log entry" in page
    assert "raw model output, markdown unrendered" in page
    assert '<mark class="unbound">2022</mark>' not in page
    assert '<mark class="unbound">2026</mark>' not in page
    assert "logs/demo/baseline.jsonl" in page


def test_highlight_skips_years_and_decimal_counts() -> None:
    from proofline.api.demo_artifacts import highlight_numbers

    html = highlight_numbers(
        "Prepared 10 December 2026. Launched in 2022 with 5 decimals. Price $0.0000016348."
    )
    assert "2022" in html
    assert "2026" in html
    assert '<mark class="unbound">2022</mark>' not in html
    assert '<mark class="unbound">2026</mark>' not in html
    assert '<mark class="unbound">5</mark>' not in html
    assert "$0.0000016348" in html
    assert "unbound" in html


def test_blocked_page_shows_rule(tmp_path) -> None:
    (tmp_path / "blocked-1.json").write_text(
        '{"blocked": true, "report_id": "blocked-1", "rule": "FW-01",'
        ' "claim_id": "c1", "detail": "template contains a number",'
        ' "claim_value": "9", "receipt_value": "8"}\n',
        encoding="utf-8",
    )
    response = TestClient(create_app(tmp_path)).get("/r/blocked-1")
    assert response.status_code == 200
    assert "FW-01" in response.text
    assert "c1" in response.text
    assert ">8<" in response.text or "8" in response.text

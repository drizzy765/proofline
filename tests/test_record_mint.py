"""Offline checks for the mint recorder. No network."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from proofline.coingecko.record import main, record_mint
from proofline.config import load_settings

FAKE_KEY = "test-key-not-real"
MINT = "Mint111"


class _FakeTransport:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict[str, str], dict[str, str]]] = []

    def send(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        query: dict[str, str],
    ) -> tuple[int, bytes]:
        self.calls.append((method, url, dict(headers), dict(query)))
        status = 403 if url.endswith("/top_holders") else 200
        body = json.dumps({"echo": FAKE_KEY}).encode()
        return status, body


def test_missing_mint_is_refused() -> None:
    with pytest.raises(SystemExit):
        main([])


def test_record_writes_status_and_strips_the_key(tmp_path, capsys: pytest.CaptureFixture[str]) -> None:
    settings = load_settings(
        _env_file=None,
        coingecko_api_key=FAKE_KEY,
        coingecko_plan="analyst",
    )
    transport = _FakeTransport()
    when = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)

    written = record_mint(MINT, settings, transport, tmp_path, when)

    assert len(written) == 5
    assert len(transport.calls) == 5
    assert [call[1].rsplit("/", 1)[-1] for call in transport.calls if call[1].endswith("/top_holders")] == [
        "top_holders"
    ]
    holders = [call for call in transport.calls if call[1].endswith("/top_holders")]
    assert len(holders) == 1
    for _method, url, headers, query in transport.calls:
        assert FAKE_KEY not in url
        assert "x_cg_pro_api_key" not in query
        assert headers == {"x-cg-pro-api-key": FAKE_KEY}
    lines = capsys.readouterr().out.splitlines()
    assert lines == [
        "search 200",
        "onchain_token 200",
        "onchain_token_pools 200",
        "onchain_top_holders 403",
        "onchain_token_info 200",
    ]
    saved = json.loads((tmp_path / f"{MINT}-onchain_top_holders.json").read_text(encoding="utf-8"))
    assert saved["label"] == "recorded"
    assert saved["endpoint_key"] == "onchain_top_holders"
    assert saved["http_status"] == 403
    assert saved["recorded_at"] == "2026-12-05T12:00:00Z"
    assert saved["body"] == {"echo": "[redacted]"}
    assert "headers" not in saved
    text = (tmp_path / f"{MINT}-onchain_top_holders.json").read_text(encoding="utf-8")
    assert FAKE_KEY not in text
    assert "x-cg-" not in text
    assert "COINGECKO_API_KEY" not in text

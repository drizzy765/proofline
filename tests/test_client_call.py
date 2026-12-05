"""Offline receipts for the CoinGecko client. No network."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from proofline.canonical import loads
from proofline.coingecko.client import call
from proofline.config import load_settings
from proofline.ledger.models import Subject
from proofline.ledger.store import Ledger

FAKE_KEY = "test-key-not-real"
NOW = datetime(2026, 12, 5, 13, 24, 50, tzinfo=UTC)
SUBJECT = Subject(type="solana_mint", id="mint")


class _Scripted:
    def __init__(self, responses: list[object]) -> None:
        self._responses = list(responses)
        self.sends = 0

    def send(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        query: dict[str, str],
    ) -> tuple[int, bytes] | tuple[int, bytes, float | None]:
        self.sends += 1
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        assert isinstance(item, tuple)
        return item


def _settings():
    return load_settings(
        _env_file=None,
        coingecko_api_key=FAKE_KEY,
        coingecko_plan="analyst",
    )


def _call(tmp_path, transport, sleeper=None, query=None):
    ledger = Ledger(tmp_path / "ledger.sqlite")
    receipt = call(
        "onchain_token",
        path_params={"network": "solana", "address": "mint"},
        query={} if query is None else query,
        subject=SUBJECT,
        run_id="run-1",
        ledger=ledger,
        settings=_settings(),
        now=NOW,
        transport=transport,
        sleeper=sleeper,
    )
    return ledger, receipt


def test_success_stores_canonical_body(tmp_path) -> None:
    transport = _Scripted([(200, b'{"z": 1, "a": "1.50"}')])

    ledger, receipt = _call(tmp_path, transport)

    assert receipt.source == "rest"
    assert receipt.http_status == 200
    assert receipt.error is None
    assert receipt.fetched_at == "2026-12-05T13:24:50Z"
    assert receipt.url_path == "/onchain/networks/solana/tokens/mint"
    assert "pro-api" not in receipt.url_path
    assert FAKE_KEY not in receipt.params.values()
    stored = ledger.get_body(receipt.response_sha256)
    assert loads(stored) == {"a": "1.50", "z": 1}
    dumped = receipt.model_dump(mode="json", by_alias=True)
    assert FAKE_KEY not in str(dumped)
    assert FAKE_KEY not in stored


def test_transport_failure_appends_null_body(tmp_path) -> None:
    transport = _Scripted([RuntimeError(FAKE_KEY)])

    ledger, receipt = _call(tmp_path, transport)

    assert receipt.http_status is None
    assert receipt.error == "request failed"
    assert ledger.get_body(receipt.response_sha256) == "null"
    assert FAKE_KEY not in repr(receipt)
    assert FAKE_KEY not in str(receipt.model_dump(mode="json", by_alias=True))


def test_non_json_success_sets_error(tmp_path) -> None:
    transport = _Scripted([(200, b"not-json")])

    ledger, receipt = _call(tmp_path, transport)

    assert receipt.http_status == 200
    assert receipt.error == "response was not JSON"
    assert loads(ledger.get_body(receipt.response_sha256)) == "not-json"


def test_client_error_json_keeps_status(tmp_path) -> None:
    transport = _Scripted([(404, b'{"error":"missing"}')])

    _ledger, receipt = _call(tmp_path, transport)

    assert receipt.http_status == 404
    assert receipt.error is None


def test_three_429_attempts_do_not_sleep_past_the_cap(tmp_path) -> None:
    transport = _Scripted(
        [
            (429, b"{}", 2.0),
            (429, b"{}", None),
            (429, b"{}", 9.0),
        ]
    )
    delays: list[float] = []

    ledger, receipt = _call(tmp_path, transport, sleeper=delays.append)

    assert transport.sends == 3
    assert delays == [2.0, 1.0]
    assert receipt.http_status == 429
    assert ledger.verify_chain("run-1").ok is True
    assert len(ledger.list_run("run-1")) == 3


def test_429_then_200_returns_the_success(tmp_path) -> None:
    transport = _Scripted([(429, b"{}", 1.5), (200, b'{"ok":true}')])
    delays: list[float] = []

    ledger, receipt = _call(tmp_path, transport, sleeper=delays.append)

    assert delays == [1.5]
    assert receipt.http_status == 200
    assert receipt.seq == 1
    assert ledger.list_run("run-1")[0].http_status == 429


def test_cache_skips_the_transport(tmp_path) -> None:
    transport = _Scripted([(200, b'{"ok":true}')])
    ledger = Ledger(tmp_path / "ledger.sqlite")
    kwargs = {
        "path_params": {"network": "solana", "address": "mint"},
        "query": {"include": "1"},
        "subject": SUBJECT,
        "run_id": "run-1",
        "ledger": ledger,
        "settings": _settings(),
        "now": NOW,
        "transport": transport,
        "sleeper": None,
    }

    first = call("onchain_token", **kwargs)
    second = call("onchain_token", **kwargs)

    assert transport.sends == 1
    assert second.receipt_id == first.receipt_id


def test_500_is_not_retried(tmp_path) -> None:
    transport = _Scripted([(500, b'{"error":"down"}'), (200, b'{"ok":true}')])
    delays: list[float] = []

    _ledger, receipt = _call(tmp_path, transport, sleeper=delays.append)

    assert transport.sends == 1
    assert delays == []
    assert receipt.http_status == 500


def test_key_in_json_body_is_redacted(tmp_path) -> None:
    raw = json.dumps({"secret": FAKE_KEY}).encode()
    transport = _Scripted([(200, raw)])

    ledger, receipt = _call(tmp_path, transport)

    stored = ledger.get_body(receipt.response_sha256)
    assert FAKE_KEY not in stored
    assert "[redacted]" in stored
"""MCP preferred, REST fallback. No network."""

from __future__ import annotations

from datetime import UTC, datetime

from proofline.coingecko.client import call
from proofline.coingecko.mcp_client import PreferMcpThenRest, execute_code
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


def test_execute_code_does_not_include_the_key() -> None:
    code = execute_code("/search", {"query": "mint"})
    assert code is not None
    assert FAKE_KEY not in code
    assert "x-cg-" not in code
    token = execute_code("/onchain/networks/solana/tokens/mint", {})
    assert token is not None
    assert "getAddress" in token
    assert FAKE_KEY not in token


def test_mcp_success_writes_source_mcp(tmp_path) -> None:
    rest = _Scripted([(500, b"no")])
    mcp = _Scripted([(200, b'{"ok": true}')])
    transport = PreferMcpThenRest(rest, mcp.send)
    ledger = Ledger(tmp_path / "ledger.sqlite")
    receipt = call(
        "onchain_token",
        path_params={"network": "solana", "address": "mint"},
        query={},
        subject=SUBJECT,
        run_id="run-1",
        ledger=ledger,
        settings=load_settings(
            _env_file=None, coingecko_api_key=FAKE_KEY, coingecko_plan="analyst"
        ),
        now=NOW,
        transport=transport,
    )
    assert receipt.source == "mcp"
    assert receipt.http_status == 200
    assert rest.sends == 0
    assert mcp.sends == 1
    dumped = receipt.model_dump(mode="json", by_alias=True)
    assert FAKE_KEY not in str(dumped)


def test_mcp_failure_falls_back_to_rest(tmp_path) -> None:
    rest = _Scripted([(200, b'{"ok": true}')])

    def _boom(method, url, headers, query):
        raise RuntimeError("mcp down")

    transport = PreferMcpThenRest(rest, _boom)
    ledger = Ledger(tmp_path / "ledger.sqlite")
    receipt = call(
        "search",
        path_params={},
        query={"query": "mint"},
        subject=Subject(type="coingecko_id", id="search"),
        run_id="run-1",
        ledger=ledger,
        settings=load_settings(
            _env_file=None, coingecko_api_key=FAKE_KEY, coingecko_plan="analyst"
        ),
        now=NOW,
        transport=transport,
    )
    assert receipt.source == "rest"
    assert receipt.http_status == 200
    assert rest.sends == 1
    assert FAKE_KEY not in str(receipt.model_dump(mode="json", by_alias=True))

"""Front door: one replayed release, one injected block, one ambiguous ticker.

No CoinGecko call and no model call. The injected figure is a one-digit edit
of the recorded price. The search file is labelled synthetic.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from proofline.agent.runner import run_all
from proofline.agent.store import RunStore
from proofline.api.app import create_app
from proofline.api.report_page import VERIFIED_SENTENCE
from proofline.canonical import loads
from proofline.claims.render import format_value
from proofline.coingecko.catalog import resolve_pointer

_ROOT = Path(__file__).resolve().parents[1]
_RECORDED = _ROOT / "tests" / "fixtures" / "recorded"
_BUNDLE = _ROOT / "examples" / "bundles" / "hand-built.json"
_MINT = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
_NOW = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
_SENTINEL = "sentinel-secret-value"


def test_replay_releases_the_recorded_mint(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("COINGECKO_API_KEY", _SENTINEL)
    monkeypatch.setattr(
        "proofline.agent.runner.load_settings",
        lambda **_kwargs: (_ for _ in ()).throw(AssertionError("replay loaded settings")),
    )
    client = _client(tmp_path, _RECORDED)
    started = client.post("/runs", data={"query": _MINT, "replay": "on"})
    assert started.status_code == 200
    assert "Fetching" in started.text
    assert "Writing" in started.text
    assert "Checking" in started.text
    assert 'class="is-current"' in started.text
    assert _SENTINEL not in started.text
    advance_url = _advance_url(started.text)
    writing = client.post(advance_url)
    assert 'class="is-current">Writing' in writing.text
    checking = client.post(advance_url)
    assert 'class="is-current">Checking' in checking.text
    done = client.post(advance_url)
    assert done.headers["hx-redirect"].startswith("/r/")
    page = client.get(done.headers["hx-redirect"])
    assert page.status_code == 200
    assert VERIFIED_SENTENCE in page.text
    raw = _recorded_price()
    assert format_value(raw, "usd") in page.text
    receipt = client.get(done.headers["hx-redirect"] + "/lines/price_usd")
    assert receipt.status_code == 200
    assert raw in receipt.text
    assert "/data/attributes/price_usd" in receipt.text
    assert _SENTINEL not in page.text
    assert _SENTINEL not in receipt.text
    home = client.get("/")
    assert home.status_code == 200
    assert "Run memo" in home.text
    assert "Replay recorded data" in home.text
    assert _MINT in home.text
    assert "released" in home.text
    run_id = done.headers["hx-redirect"].rsplit("/", 1)[-1]
    bundle = (tmp_path / "runs" / run_id / "bundle.json").read_text(encoding="utf-8")
    assert '"name": "replay"' in bundle
    assert '"provider": "recorded"' in bundle
    assert "hand-built" not in bundle
    assert _SENTINEL not in bundle


def test_injected_figure_is_blocked(tmp_path: Path) -> None:
    before = _BUNDLE.read_bytes()
    raw = _recorded_price()
    flipped = _flip_last_digit(raw)
    store = RunStore(tmp_path / "runs")
    run = run_all(
        store,
        _MINT,
        replay=True,
        recorded_dir=_RECORDED,
        now=_NOW,
        mutate=_flip_price,
    )
    assert run.outcome == "blocked"
    assert any(item.rule == "FW-05" and item.claim_id == "c1" for item in run.blocks)
    matched = next(item for item in run.blocks if item.rule == "FW-05" and item.claim_id == "c1")
    assert matched.claim_value == flipped
    assert matched.receipt_value == raw
    assert matched.field_path == "/data/attributes/price_usd"
    client = _client(tmp_path, _RECORDED)
    page = client.get(f"/r/{run.id}")
    assert page.status_code == 200
    assert "FW-05" in page.text
    assert "c1" in page.text
    assert flipped in page.text
    assert raw in page.text
    assert "value does not match the receipt" in page.text
    assert VERIFIED_SENTENCE not in page.text
    assert format_value(raw, "usd") not in page.text
    assert not (tmp_path / "runs" / run.id / "bundle.json").exists()
    assert _BUNDLE.read_bytes() == before
    home = client.get("/")
    assert run.id in home.text
    assert "blocked" in home.text
    assert _NOW.strftime("%Y-%m-%dT%H:%M:%SZ") in home.text


def test_ambiguous_ticker_lists_candidates_and_picks_none(tmp_path: Path) -> None:
    recorded = tmp_path / "recorded"
    recorded.mkdir()
    coins = [
        _coin("acme-one", "Acme One", "AC1"),
        _coin("acme-two", "Acme Two", "AC2"),
    ]
    (recorded / "acme-search.json").write_text(
        json.dumps(_search_document("acme", coins), indent=2) + "\n",
        encoding="utf-8",
    )
    client = _client(tmp_path, recorded)
    started = client.post("/runs", data={"query": "acme", "replay": "on"})
    advance_url = _advance_url(started.text)
    done = client.post(advance_url)
    assert done.headers["hx-redirect"].startswith("/r/")
    page = client.get(done.headers["hx-redirect"])
    assert page.status_code == 200
    assert "More than one coin" in page.text
    assert "No coin was selected" in page.text
    assert "This search receipt is synthetic." in page.text
    assert "Acme One" in page.text
    assert "Acme Two" in page.text
    assert "AC1" in page.text
    assert "AC2" in page.text
    assert "acme-one" in page.text
    assert "acme-two" in page.text
    assert "TRAPMINT" not in page.text
    assert 'name="query"' not in page.text
    assert VERIFIED_SENTENCE not in page.text
    assert "not available from CoinGecko" not in page.text
    assert "0.000001635" not in page.text
    run_id = done.headers["hx-redirect"].rsplit("/", 1)[-1]
    folder = tmp_path / "runs" / run_id
    assert not (folder / "bundle.json").exists()
    assert not (folder / "memo.json").exists()
    saved = loads((folder / "search-receipt.json").read_text(encoding="utf-8"))
    assert isinstance(saved, dict)
    assert saved["label"] == "synthetic"
    body = saved["body"]
    assert isinstance(body, dict)
    assert [coin["id"] for coin in body["coins"]] == ["acme-one", "acme-two"]
    home = client.get("/")
    assert "ambiguous" in home.text


def test_one_coin_without_a_mint_is_unresolved(tmp_path: Path) -> None:
    recorded = tmp_path / "recorded"
    recorded.mkdir()
    (recorded / "solo-search.json").write_text(
        json.dumps(_search_document("solo", [_coin("solo-coin", "Solo Coin", "SOLO")])) + "\n",
        encoding="utf-8",
    )
    client = _client(tmp_path, recorded)
    started = client.post("/runs", data={"query": "solo", "replay": "on"})
    done = client.post(_advance_url(started.text))
    page = client.get(done.headers["hx-redirect"])
    assert page.status_code == 200
    assert page.text.count("No Solana mint in that search receipt.") >= 1
    assert "Solo Coin" in page.text
    assert "Not selected." in page.text
    assert "TRAPMINT" not in page.text
    assert "not available from CoinGecko" not in page.text


def test_live_run_without_model_settings_omits_the_key(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("COINGECKO_API_KEY", _SENTINEL)
    monkeypatch.setenv("LLM_BASE_URL", "")
    monkeypatch.setenv("LLM_MODEL", "")

    def _network(*_args, **_kwargs):
        raise AssertionError("live run called the network")

    monkeypatch.setattr("proofline.coingecko.client.HttpxTransport.send", _network)
    client = _client(tmp_path, _RECORDED)
    started = client.post("/runs", data={"query": _MINT})
    done = client.post(_advance_url(started.text))
    assert "hx-redirect" not in done.headers
    assert "model settings are missing" in done.text
    assert _SENTINEL not in done.text
    for path in (tmp_path / "runs").rglob("*.json"):
        assert _SENTINEL not in path.read_text(encoding="utf-8")


def test_hand_built_and_proof_stay(tmp_path: Path) -> None:
    before = _BUNDLE.read_bytes()
    client = _client(tmp_path, _RECORDED)
    page = client.get("/r/hand-built")
    assert page.status_code == 200
    assert VERIFIED_SENTENCE in page.text
    missing = client.get("/r/missing")
    assert missing.status_code == 404
    assert missing.text.count("No report with that id.") == 1
    proof = client.get("/proof")
    assert proof.status_code == 404
    assert _BUNDLE.read_bytes() == before


def _client(tmp_path: Path, recorded: Path) -> TestClient:
    return TestClient(
        create_app(
            _BUNDLE.parent,
            runs_dir=tmp_path / "runs",
            recorded_dir=recorded,
        )
    )


def _advance_url(html: str) -> str:
    marker = 'hx-post="'
    start = html.index(marker) + len(marker)
    return html[start : html.index('"', start)]


def _recorded_price() -> str:
    document = loads((_RECORDED / f"{_MINT}-onchain_token.json").read_text(encoding="utf-8"))
    assert isinstance(document, dict)
    body = document["body"]
    node = resolve_pointer(body, "/data/attributes/price_usd")
    assert isinstance(node, str)
    return node


def _flip_price(payload: dict[str, object]) -> None:
    claims = payload["claims"]
    assert isinstance(claims, list)
    for claim in claims:
        assert isinstance(claim, dict)
        if claim.get("metric") == "price_usd":
            value = claim["value"]
            assert isinstance(value, str)
            claim["value"] = _flip_last_digit(value)


def _flip_last_digit(value: str) -> str:
    chars = list(value)
    for index in range(len(chars) - 1, -1, -1):
        if chars[index].isdigit():
            chars[index] = "0" if chars[index] != "0" else "1"
            return "".join(chars)
    raise AssertionError("value has no digit")


def _coin(coin_id: str, name: str, symbol: str) -> dict[str, object]:
    return {
        "id": coin_id,
        "name": name,
        "symbol": symbol,
        "api_symbol": coin_id,
        "market_cap_rank": None,
        "thumb": "https://example.invalid/t.png",
        "large": "https://example.invalid/l.png",
        "platforms": {"solana": "TRAPMINT"},
    }


def _search_document(ticker: str, coins: list[dict[str, object]]) -> dict[str, object]:
    return {
        "label": "synthetic",
        "recorded_at": "2026-12-07T00:00:00Z",
        "endpoint_key": "search",
        "http_status": 200,
        "url_path": "/search",
        "params": {"query": ticker},
        "error": None,
        "body": {
            "coins": coins,
            "rwas": [],
            "exchanges": [],
            "icos": [],
            "categories": [],
            "nfts": [],
        },
    }

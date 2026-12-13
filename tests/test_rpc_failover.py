"""RPC retry, failover, and the surface-safe error message. No network."""

from __future__ import annotations

import httpx
import pytest

from proofline.solana.rpc import HttpxRpc, RpcError, rpc_urls, safe_endpoint


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_fails_over_to_the_backup_endpoint() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if "mainnet-beta" in str(request.url):
            return httpx.Response(429, json={"error": {"message": "rate limited"}})
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": {"ok": True}})

    rpc = HttpxRpc("https://api.mainnet-beta.solana.com", client=_client(handler), attempts=1)
    assert rpc.call("getHealth", []) == {"ok": True}
    assert rpc.last_endpoint == "https://solana.publicnode.com"


def test_retries_an_endpoint_before_failing_over() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if "mainnet-beta" in str(request.url):
            return httpx.Response(500)
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": "ok"})

    rpc = HttpxRpc(
        "https://api.mainnet-beta.solana.com",
        client=_client(handler),
        attempts=3,
        backoff_s=(0.0, 0.0),
        sleeper=lambda s: None,
    )
    assert rpc.call("getHealth", []) == "ok"
    assert calls.count("https://api.mainnet-beta.solana.com") == 3
    assert rpc.last_endpoint == "https://solana.publicnode.com"


def test_total_failure_message_is_surface_safe() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    rpc = HttpxRpc("https://api.devnet.solana.com", client=_client(handler), attempts=1)
    with pytest.raises(RpcError) as exc:
        rpc.call("getHealth", [])
    assert "unreachable" not in str(exc.value)
    assert "could not reach Solana" in str(exc.value)


def test_safe_endpoint_never_embeds_a_key() -> None:
    assert safe_endpoint("https://mainnet.helius-rpc.com/?api-key=secret") == "helius"
    assert "secret" not in safe_endpoint("https://mainnet.helius-rpc.com/?api-key=secret")


def _rpc(url: str, handler) -> HttpxRpc:
    return HttpxRpc(
        url,
        client=_client(handler),
        attempts=3,
        backoff_s=(0.0, 0.0, 0.0),
        sleeper=lambda _s: None,
    )


def test_get_transaction_retries_absent_then_fails_over() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if "mainnet-beta" in str(request.url):
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": None})
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": {"slot": 1}})

    rpc = _rpc("https://api.mainnet-beta.solana.com", handler)
    assert rpc.call("getTransaction", ["sig", {}]) == {"slot": 1}
    assert rpc.last_endpoint == "https://solana.publicnode.com"
    assert calls.count("https://api.mainnet-beta.solana.com") == 3


def test_get_transaction_transport_failure_fails_over() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "mainnet-beta" in str(request.url):
            return httpx.Response(500)
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": {"slot": 2}})

    rpc = _rpc("https://api.mainnet-beta.solana.com", handler)
    assert rpc.call("getTransaction", ["sig", {}]) == {"slot": 2}
    assert rpc.last_endpoint == "https://solana.publicnode.com"


def test_get_transaction_all_absent_returns_none() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": None})

    rpc = _rpc("https://api.devnet.solana.com", handler)
    assert rpc.call("getTransaction", ["sig", {}]) is None


def test_mainnet_has_four_public_endpoints() -> None:
    urls = rpc_urls("https://api.mainnet-beta.solana.com")
    assert len(urls) >= 4
    assert "https://rpc.ankr.com/solana" in urls


def test_helius_key_is_prepended_and_redacted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HELIUS_API_KEY", "test-helius-not-a-real-key")
    urls = rpc_urls("https://api.mainnet-beta.solana.com")
    assert urls[0].startswith("https://mainnet.helius-rpc.com/")
    assert safe_endpoint(urls[0]) == "helius"
    assert "test-helius-not-a-real-key" not in safe_endpoint(urls[0])


def test_missing_memo_body_is_retryable() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(
                200,
                json={"jsonrpc": "2.0", "id": 1, "result": {"slot": 1, "meta": {}}},
            )
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": {"slot": 9}})

    rpc = _rpc("https://api.devnet.solana.com", handler)

    def retry_if(result: object) -> bool:
        return not (isinstance(result, dict) and result.get("slot") == 9)

    assert rpc.call("getTransaction", ["sig", {}], retry_if=retry_if) == {"slot": 9}
    assert calls["n"] == 3


def test_exhausted_ladder_sleeps_the_three_second_backoff() -> None:
    waits: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": None})

    rpc = HttpxRpc(
        "https://api.mainnet-beta.solana.com",
        client=_client(handler),
        attempts=3,
        backoff_s=(0.4, 1.2, 3.0),
        sleeper=waits.append,
    )
    assert rpc.call("getTransaction", ["sig", {}]) is None
    assert 3.0 in waits
    assert sum(waits) > 3.0


def test_deadline_caps_the_ladder() -> None:
    now = {"t": 0.0}
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(500)

    def sleeper(seconds: float) -> None:
        now["t"] += seconds

    rpc = HttpxRpc(
        "https://rpc.example.invalid",
        client=_client(handler),
        attempts=3,
        backoff_s=(0.5, 0.5, 0.5),
        deadline_s=1.0,
        sleeper=sleeper,
        clock=lambda: now["t"],
    )
    with pytest.raises(RpcError):
        rpc.call("getHealth", [])
    assert now["t"] <= 1.0
    assert calls["n"] == 2

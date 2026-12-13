"""Minimal Solana JSON-RPC. Tests pass a fake ``call``.

The HTTP client retries each endpoint with exponential backoff and fails over
to backup endpoints. ``last_endpoint`` records which endpoint answered, and the
final ``RpcError`` message is safe to show on any surface (no "unreachable").
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Sequence
from typing import Protocol

import httpx

DEFAULT_ATTEMPTS = 3
DEFAULT_BACKOFF_S: tuple[float, ...] = (0.4, 1.2, 3.0)
DEFAULT_TIMEOUT_S = 15.0

_RPC_FALLBACKS: dict[str, list[str]] = {
    "https://api.mainnet-beta.solana.com": [
        "https://api.mainnet-beta.solana.com",
        "https://solana.publicnode.com",
        "https://solana.drpc.org",
        "https://rpc.ankr.com/solana",
    ],
    "https://api.devnet.solana.com": [
        "https://api.devnet.solana.com",
        "https://api.devnet.solana.com",
    ],
}


class RpcError(Exception):
    """The RPC call did not return a result. The message is a short public string."""


class Rpc(Protocol):
    """One JSON-RPC call. ``params`` is the JSON-RPC params array."""

    def call(self, method: str, params: list[object]) -> object:
        """Return the result value. Raise ``RpcError`` when the call fails."""


def rpc_urls(primary: str) -> list[str]:
    """Return the endpoint list for ``primary``.

    Keyed Helius/QuickNode URLs and ``PROOFLINE_RPC_URLS`` (comma-separated)
    are prepended when set. Env values are never logged.
    """
    extra = _keyed_rpc_urls()
    fallbacks = _RPC_FALLBACKS.get(primary, [primary])
    seen: set[str] = set()
    ordered: list[str] = []
    for url in extra + fallbacks:
        if url not in seen:
            seen.add(url)
            ordered.append(url)
    return ordered


def _keyed_rpc_urls() -> list[str]:
    """Helius, QuickNode, and ``PROOFLINE_RPC_URLS``. Never log the return value."""
    urls: list[str] = []
    helius = os.environ.get("HELIUS_API_KEY", "").strip()
    if helius:
        urls.append(f"https://mainnet.helius-rpc.com/?api-key={helius}")
    quick = os.environ.get("QUICKNODE_RPC_URL", "").strip() or os.environ.get(
        "PROOFLINE_QUICKNODE_URL", ""
    ).strip()
    if quick:
        urls.append(quick)
    extra = os.environ.get("PROOFLINE_RPC_URLS", "")
    urls.extend(item.strip() for item in extra.split(",") if item.strip())
    return urls


def safe_endpoint(url: str) -> str:
    """A short label for an endpoint that never embeds an API key."""
    if url.startswith("https://api.mainnet-beta.solana.com"):
        return "mainnet-beta (public)"
    if url.startswith("https://solana.publicnode.com"):
        return "publicnode"
    if url.startswith("https://solana.drpc.org"):
        return "drpc"
    if url.startswith("https://rpc.ankr.com/solana"):
        return "ankr"
    if "helius-rpc.com" in url:
        return "helius"
    if "quiknode" in url or "quicknode" in url:
        return "quicknode"
    if url.startswith("https://api.devnet.solana.com"):
        return "devnet (public)"
    return "configured rpc"


class HttpxRpc:
    """POST a JSON-RPC request with retry and failover across endpoints.

    ``url`` is the primary endpoint. Backup endpoints come from ``_RPC_FALLBACKS``
    and ``PROOFLINE_RPC_URLS``. Each endpoint is tried ``attempts`` times with
    ``backoff_s`` between attempts. On total failure ``RpcError`` carries a
    surface-safe message.
    """

    def __init__(
        self,
        url: str,
        *,
        client: httpx.Client | None = None,
        attempts: int = DEFAULT_ATTEMPTS,
        backoff_s: Sequence[float] = DEFAULT_BACKOFF_S,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        attempt_timeout_s: float | None = None,
        deadline_s: float | None = None,
        sleeper=time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.url = url
        self._urls = rpc_urls(url)
        self._client = client if client is not None else httpx.Client(timeout=timeout_s)
        self._owns_client = client is None
        self._attempts = attempts
        self._backoff = list(backoff_s)
        self._attempt_timeout_s = attempt_timeout_s
        self._deadline_s = deadline_s
        self._deadline_at: float | None = None
        self._clock = clock
        self._sleeper = sleeper
        self.last_endpoint: str | None = None

    def call(self, method: str, params: list[object], *, retry_if=None) -> object:
        self._deadline_at = (
            self._clock() + self._deadline_s if self._deadline_s is not None else None
        )
        if method == "getTransaction":
            return self._call_transaction(method, params, retry_if=retry_if)
        return self._call_plain(method, params)

    def _remaining(self) -> float | None:
        if self._deadline_at is None:
            return None
        return self._deadline_at - self._clock()

    def _expired(self) -> bool:
        remaining = self._remaining()
        return remaining is not None and remaining <= 0

    def _call_plain(self, method: str, params: list[object]) -> object:
        last: Exception | None = None
        for url in self._urls:
            for attempt in range(self._attempts):
                if self._expired():
                    raise RpcError("could not reach Solana just now") from last
                try:
                    result = self._post(url, method, params)
                except RpcError as exc:
                    last = exc
                    if attempt + 1 < self._attempts:
                        self._wait(attempt)
                    continue
                self.last_endpoint = url
                return result
        raise RpcError("could not reach Solana just now") from last

    def _call_transaction(self, method: str, params: list[object], *, retry_if=None) -> object:
        """getTransaction: every endpoint, up to ``attempts`` times, with backoff.

        Null results and ``retry_if(result)`` are retryable, not terminal.
        Returns None only after the ladder is exhausted on absent memos.
        """
        last: Exception | None = None
        saw_absent = False
        urls = self._urls
        for url_index, url in enumerate(urls):
            for attempt in range(self._attempts):
                if self._expired():
                    raise RpcError("could not reach Solana just now") from last
                try:
                    result = self._post(url, method, params)
                except RpcError as exc:
                    last = exc
                    if self._more_tries(url_index, attempt, len(urls)):
                        self._sleep_attempt(attempt)
                    continue
                if not _retryable_result(result, retry_if):
                    self.last_endpoint = url
                    return result
                saw_absent = True
                if self._more_tries(url_index, attempt, len(urls)):
                    self._sleep_attempt(attempt)
        if saw_absent:
            return None
        raise RpcError("could not reach Solana just now") from last

    def _more_tries(self, url_index: int, attempt: int, url_count: int) -> bool:
        return attempt + 1 < self._attempts or url_index + 1 < url_count

    def _sleep_attempt(self, attempt: int) -> None:
        if not self._backoff:
            return
        wait = self._backoff[min(attempt, len(self._backoff) - 1)]
        remaining = self._remaining()
        if remaining is not None:
            wait = min(wait, max(0.0, remaining))
        if wait > 0:
            self._sleeper(wait)

    def _wait(self, index: int) -> int:
        self._sleep_attempt(index)
        return index + 1

    def _post(self, url: str, method: str, params: list[object]) -> object:
        remaining = self._remaining()
        if remaining is not None and remaining <= 0:
            raise RpcError("rpc deadline reached")
        timeout = remaining
        if self._attempt_timeout_s is not None:
            timeout = (
                min(timeout, self._attempt_timeout_s)
                if timeout is not None
                else self._attempt_timeout_s
            )
        payload = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        try:
            if timeout is not None:
                response = self._client.post(url, json=payload, timeout=max(0.05, timeout))
            else:
                response = self._client.post(url, json=payload)
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise RpcError("rpc is unreachable") from exc
        if not isinstance(payload, dict):
            raise RpcError("rpc response was not an object")
        error = payload.get("error")
        if error is not None:
            message = error.get("message") if isinstance(error, dict) else None
            if not isinstance(message, str) or message == "" or len(message) > 200:
                message = "rpc request failed"
            raise RpcError(message)
        return payload.get("result")

    def close(self) -> None:
        if self._owns_client:
            self._client.close()


def _retryable_result(result: object, retry_if) -> bool:
    """True when this response should be retried on another attempt or endpoint."""
    if retry_if is not None:
        return bool(retry_if(result))
    return result is None

"""Minimal Solana JSON-RPC. Tests pass a fake ``call``.

The HTTP client retries each endpoint with exponential backoff and fails over
to backup endpoints. ``last_endpoint`` records which endpoint answered, and the
final ``RpcError`` message is safe to show on any surface (no "unreachable").
"""

from __future__ import annotations

import os
import time
from collections.abc import Sequence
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

    ``PROOFLINE_RPC_URLS`` (comma-separated) is prepended when set, so a
    Helius/QuickNode URL with a key can become the first endpoint. The env value
    is never logged.
    """
    env = os.environ.get("PROOFLINE_RPC_URLS", "")
    extra = [item.strip() for item in env.split(",") if item.strip()]
    return extra + _RPC_FALLBACKS.get(primary, [primary])


def safe_endpoint(url: str) -> str:
    """A short label for an endpoint that never embeds an API key."""
    if url.startswith("https://api.mainnet-beta.solana.com"):
        return "mainnet-beta (public)"
    if url.startswith("https://solana.publicnode.com"):
        return "publicnode"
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
        sleeper=time.sleep,
    ) -> None:
        self.url = url
        self._urls = rpc_urls(url)
        self._client = client if client is not None else httpx.Client(timeout=timeout_s)
        self._owns_client = client is None
        self._attempts = attempts
        self._backoff = list(backoff_s)
        self._sleeper = sleeper
        self.last_endpoint: str | None = None

    def call(self, method: str, params: list[object]) -> object:
        if method == "getTransaction":
            return self._call_transaction(method, params)
        return self._call_plain(method, params)

    def _call_plain(self, method: str, params: list[object]) -> object:
        last: Exception | None = None
        for url in self._urls:
            for attempt in range(self._attempts):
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

    def _call_transaction(self, method: str, params: list[object]) -> object:
        """getTransaction with per-endpoint retry.

        A transport failure moves to the next endpoint. A null result ("memo
        absent in this response") retries the same endpoint once, then moves on.
        Returns None only when every endpoint consistently returns null.
        """
        last: Exception | None = None
        saw_absent = False
        wait = 0
        for url in self._urls:
            try:
                result = self._post(url, method, params)
            except RpcError as exc:
                last = exc
                wait = self._wait(wait)
                continue
            if result is not None:
                self.last_endpoint = url
                return result
            saw_absent = True
            wait = self._wait(wait)
            try:
                result = self._post(url, method, params)
            except RpcError as exc:
                last = exc
                wait = self._wait(wait)
                continue
            if result is not None:
                self.last_endpoint = url
                return result
        if saw_absent:
            return None
        raise RpcError("could not reach Solana just now") from last

    def _wait(self, index: int) -> int:
        if self._backoff:
            self._sleeper(self._backoff[min(index, len(self._backoff) - 1)])
        return index + 1

    def _post(self, url: str, method: str, params: list[object]) -> object:
        try:
            response = self._client.post(
                url,
                json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
            )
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

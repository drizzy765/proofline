"""Minimal Solana JSON-RPC. Tests pass a fake ``call``."""

from __future__ import annotations

from typing import Protocol

import httpx


class RpcError(Exception):
    """The RPC call did not return a result. The message is a short public string."""


class Rpc(Protocol):
    """One JSON-RPC call. ``params`` is the JSON-RPC params array."""

    def call(self, method: str, params: list[object]) -> object:
        """Return the result value. Raise ``RpcError`` when the call fails."""


class HttpxRpc:
    """POST a JSON-RPC request. HTTP failures and RPC errors become ``RpcError``."""

    def __init__(self, url: str, *, client: httpx.Client | None = None) -> None:
        self.url = url
        self._client = client if client is not None else httpx.Client(timeout=30.0)
        self._owns_client = client is None

    def call(self, method: str, params: list[object]) -> object:
        try:
            response = self._client.post(
                self.url,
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

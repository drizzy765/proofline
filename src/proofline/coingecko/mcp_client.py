"""CoinGecko MCP transport. Preferred source. REST is the fallback.

The API key arrives in ``headers`` from ``client.fetch``. It is never placed
in the URL, the query string, or the ``execute`` tool arguments. A failed MCP
attempt falls back to REST. Exceptions from MCP are discarded so header text
cannot leak.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Literal
from urllib.parse import urlparse

from proofline.coingecko.client import Transport

MCP_PRO_URL = "https://mcp.pro-api.coingecko.com/mcp"
MCP_DEMO_URL = "https://mcp.api.coingecko.com/mcp"

_McpSend = Callable[
    [str, str, dict[str, str], dict[str, str]],
    tuple[int, bytes] | tuple[int, bytes, float | None],
]


class PreferMcpThenRest:
    """Try CoinGecko MCP ``execute``, then the REST transport."""

    last_source: Literal["mcp", "rest"]

    def __init__(
        self,
        rest: Transport,
        mcp_send: _McpSend | None = None,
        *,
        mcp_url: str | None = None,
    ) -> None:
        self._rest = rest
        self._mcp_send = mcp_send
        self._mcp_url = mcp_url
        self.last_source = "rest"

    def send(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        query: dict[str, str],
    ) -> tuple[int, bytes] | tuple[int, bytes, float | None]:
        """Return a 2xx MCP body, or the REST response when MCP cannot be used."""
        mcp_result = self._try_mcp(method, url, headers, query)
        if mcp_result is not None:
            self.last_source = "mcp"
            return mcp_result
        self.last_source = "rest"
        return self._rest.send(method, url, headers, query)

    def _try_mcp(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        query: dict[str, str],
    ) -> tuple[int, bytes, float | None] | None:
        code = execute_code(_url_path(url), query)
        if code is None:
            return None
        sender = self._mcp_send if self._mcp_send is not None else _http_mcp_send
        try:
            sent = sender(method, url, dict(headers), dict(query))
        except Exception:  # noqa: BLE001 -- MCP text can repeat request headers
            return None
        if len(sent) == 2:
            status, content = sent
            retry_after_s = None
        elif len(sent) == 3:
            status, content, retry_after_s = sent
        else:
            return None
        if status is None or status < 200 or status >= 300:
            return None
        return status, content, retry_after_s


def execute_code(url_path: str, query: dict[str, str]) -> str | None:
    """TypeScript for CoinGecko MCP ``execute``. The API key is never included."""
    parts = [item for item in url_path.split("/") if item]
    if parts == ["search"]:
        query_arg = json.dumps(query.get("query", ""))
        return f"return await client.search.get({{ query: {query_arg} }});"
    if (
        len(parts) == 5
        and parts[0] == "onchain"
        and parts[1] == "networks"
        and parts[3] == "tokens"
    ):
        network = json.dumps(parts[2])
        address = json.dumps(parts[4])
        return (
            "return await client.onchain.networks.tokens.getAddress("
            f"{{ network: {network}, address: {address} }});"
        )
    if _onchain_token_tail(parts, "pools"):
        network = json.dumps(parts[2])
        address = json.dumps(parts[4])
        return (
            "return await client.onchain.networks.tokens.pools.get("
            f"{{ network: {network}, token_address: {address} }});"
        )
    if _onchain_token_tail(parts, "top_holders"):
        network = json.dumps(parts[2])
        address = json.dumps(parts[4])
        return (
            "return await client.onchain.networks.tokens.topHolders.get("
            f"{{ network: {network}, address: {address} }});"
        )
    if _onchain_token_tail(parts, "info"):
        network = json.dumps(parts[2])
        address = json.dumps(parts[4])
        return (
            "return await client.onchain.networks.tokens.info.get("
            f"{{ network: {network}, address: {address} }});"
        )
    return None


def mcp_endpoint(headers: dict[str, str], override: str | None = None) -> str:
    """Return the CoinGecko MCP URL. The key is not placed in the URL."""
    if override is not None and override != "":
        return override
    if "x-cg-pro-api-key" in {name.lower() for name in headers}:
        return MCP_PRO_URL
    return MCP_DEMO_URL


def _onchain_token_tail(parts: list[str], tail: str) -> bool:
    return (
        len(parts) == 6
        and parts[0] == "onchain"
        and parts[1] == "networks"
        and parts[3] == "tokens"
        and parts[5] == tail
    )


def _url_path(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path
    marker = "/api/v3"
    index = path.find(marker)
    if index == -1:
        return path
    return path[index + len(marker) :]


def _http_mcp_send(
    method: str,
    url: str,
    headers: dict[str, str],
    query: dict[str, str],
) -> tuple[int, bytes, float | None]:
    """One JSON-RPC ``tools/call`` to CoinGecko MCP. Failures raise."""
    _ = method
    code = execute_code(_url_path(url), query)
    if code is None:
        raise RuntimeError("mcp method is missing")
    import httpx

    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "execute", "arguments": {"code": code}},
    }
    request_headers = {
        name: value
        for name, value in headers.items()
        if name.lower() not in {"content-type", "accept"}
    }
    request_headers["Content-Type"] = "application/json"
    request_headers["Accept"] = "application/json, text/event-stream"
    endpoint = mcp_endpoint(headers)
    timeout = httpx.Timeout(30.0)
    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        response = client.post(endpoint, headers=request_headers, json=payload)
    body = _mcp_body(response.content)
    return response.status_code, body, None


def _mcp_body(raw: bytes) -> bytes:
    text = raw.decode("utf-8", errors="replace")
    parsed = _parse_jsonrpc(text)
    if not isinstance(parsed, dict):
        raise TypeError("mcp response is not JSON")
    if parsed.get("error") is not None:
        raise RuntimeError("mcp request failed")
    result = parsed.get("result")
    extracted = _tool_payload(result)
    if isinstance(extracted, (dict, list)):
        return json.dumps(extracted).encode("utf-8")
    if isinstance(extracted, str):
        try:
            json.loads(extracted)
        except json.JSONDecodeError as exc:
            raise RuntimeError("mcp body is not JSON") from exc
        return extracted.encode("utf-8")
    raise RuntimeError("mcp body is missing")


def _parse_jsonrpc(text: str) -> object:
    stripped = text.strip()
    if stripped.startswith("{"):
        return json.loads(stripped)
    for line in stripped.splitlines():
        if line.startswith("data:"):
            return json.loads(line[5:].strip())
    raise RuntimeError("mcp response is not JSON")


def _tool_payload(result: object) -> object:
    if isinstance(result, (dict, list, str)):
        if isinstance(result, dict):
            content = result.get("content")
            if isinstance(content, list) and content:
                first = content[0]
                if isinstance(first, dict) and isinstance(first.get("text"), str):
                    text = first["text"]
                    try:
                        return json.loads(text)
                    except json.JSONDecodeError:
                        return text
            structured = result.get("structuredContent")
            if structured is not None:
                return structured
        return result
    raise RuntimeError("mcp body is missing")

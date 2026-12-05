"""Outbound CoinGecko calls. The only module that may send the API key.

The key is placed in the plan header (``x-cg-pro-api-key`` or
``x-cg-demo-api-key``). It is never put in the URL, the query string, or an
exception message. Query-string auth exists in the CoinGecko docs and is not
used. https://docs.coingecko.com/reference/authentication

``fetch`` does not retry and does not append a receipt. A transport failure
returns ``http_status=None`` and ``error="request failed"`` with the original
exception discarded, because httpx error text can repeat request headers.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from urllib.parse import quote

from proofline.coingecko.endpoints import ENDPOINTS, format_path
from proofline.config import Settings

_FORBIDDEN_QUERY = frozenset(
    {
        "x_cg_pro_api_key",
        "x_cg_demo_api_key",
        "x-cg-pro-api-key",
        "x-cg-demo-api-key",
    }
)


class ClientError(Exception):
    """The call cannot be sent. The message does not contain the API key."""


class Transport(Protocol):
    """One HTTP attempt. ``send`` returns the status code and the raw body."""

    def send(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        query: dict[str, str],
    ) -> tuple[int, bytes]:
        """Perform the request. Do not log ``headers``."""


@dataclass(frozen=True)
class FetchResult:
    """One HTTP response. ``raw`` has already had the API key removed."""

    endpoint_key: str
    method: str
    url_path: str
    params: dict[str, str]
    http_status: int | None
    raw: bytes
    error: str | None


class HttpxTransport:
    """httpx transport. ``follow_redirects`` stays off so the key is not forwarded."""

    def send(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        query: dict[str, str],
    ) -> tuple[int, bytes]:
        import httpx

        timeout = httpx.Timeout(30.0)
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            response = client.request(method, url, headers=headers, params=query)
            return response.status_code, response.content


def fetch(
    endpoint_key: str,
    *,
    path_params: dict[str, str],
    query: dict[str, str],
    settings: Settings,
    transport: Transport | None = None,
) -> FetchResult:
    """GET one confirmed endpoint once.

    ``path_params`` fill the path template. ``query`` is the query string.
    Raises ``ClientError`` for an unknown endpoint or a query that would carry
    the key. Network failures are returned, not raised.
    """
    if endpoint_key not in ENDPOINTS:
        raise ClientError("unknown endpoint")
    forbidden = _FORBIDDEN_QUERY.intersection(query)
    if forbidden:
        raise ClientError("API key must not be a query parameter")
    secret = settings.coingecko_api_key_value()
    if secret in path_params.values() or secret in query.values():
        raise ClientError("API key must not be a path or query value")

    quoted = {name: quote(value, safe="") for name, value in path_params.items()}
    url_path = format_path(endpoint_key, **quoted)
    url = settings.coingecko_base_url + url_path
    headers = {settings.coingecko_header_name: secret}
    caller = transport if transport is not None else HttpxTransport()
    try:
        status, content = caller.send("GET", url, headers, dict(query))
    except Exception:  # noqa: BLE001 -- transport text can repeat the API key
        return FetchResult(
            endpoint_key=endpoint_key,
            method="GET",
            url_path=url_path,
            params=dict(query),
            http_status=None,
            raw=b"",
            error="request failed",
        )
    redacted = content.replace(secret.encode("utf-8"), b"[redacted]")
    return FetchResult(
        endpoint_key=endpoint_key,
        method="GET",
        url_path=url_path,
        params=dict(query),
        http_status=status,
        raw=redacted,
        error=None,
    )

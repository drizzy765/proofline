"""Outbound CoinGecko calls. The only module that may send the API key.

The key is placed in the plan header (``x-cg-pro-api-key`` or
``x-cg-demo-api-key``). It is never put in the URL, the query string, or an
exception message. Query-string auth exists in the CoinGecko docs and is not
used. https://docs.coingecko.com/reference/authentication

``fetch`` does not retry and does not append a receipt. A transport failure
returns ``http_status=None`` and ``error="request failed"`` with the original
exception discarded, because httpx error text can repeat request headers.

``call`` is the receipt-producing wrapper. It stores the canonical body and
appends one receipt per attempt. A 429 is retried at most three times.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal, Protocol
from urllib.parse import quote

from proofline.canonical import CanonicalError, canonical_json, loads, sha256_hex
from proofline.coingecko.endpoints import ENDPOINTS, format_path
from proofline.config import Settings
from proofline.ledger.models import Receipt, ReceiptDraft, Subject
from proofline.ledger.store import Ledger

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
    """One HTTP attempt. ``send`` returns the status code and the raw body.

    A third item, when present, is the ``Retry-After`` delay in seconds.
    Implementations must not log ``headers``.
    """

    def send(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        query: dict[str, str],
    ) -> tuple[int, bytes] | tuple[int, bytes, float | None]:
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
    retry_after_s: float | None = None


class HttpxTransport:
    """httpx transport. ``follow_redirects`` stays off so the key is not forwarded."""

    def send(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        query: dict[str, str],
    ) -> tuple[int, bytes, float | None]:
        import httpx

        timeout = httpx.Timeout(30.0)
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            response = client.request(method, url, headers=headers, params=query)
            return response.status_code, response.content, _retry_after_seconds(
                response.headers.get("Retry-After")
            )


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
        sent = caller.send("GET", url, headers, dict(query))
    except Exception:  # noqa: BLE001 -- transport text can repeat the API key
        return FetchResult(
            endpoint_key=endpoint_key,
            method="GET",
            url_path=url_path,
            params=dict(query),
            http_status=None,
            raw=b"",
            error="request failed",
            retry_after_s=None,
        )
    status, content, retry_after_s = _split_send(sent)
    redacted = content.replace(secret.encode("utf-8"), b"[redacted]")
    return FetchResult(
        endpoint_key=endpoint_key,
        method="GET",
        url_path=url_path,
        params=dict(query),
        http_status=status,
        raw=redacted,
        error=None,
        retry_after_s=retry_after_s,
    )


def call(
    endpoint_key: str,
    *,
    path_params: dict[str, str],
    query: dict[str, str],
    subject: Subject,
    run_id: str,
    ledger: Ledger,
    settings: Settings,
    now: datetime,
    transport: Transport | None = None,
    sleeper: Callable[[float], None] | None = None,
) -> Receipt:
    """Fetch one endpoint and append a receipt for every attempt.

    A previous 2xx receipt for the same run, path, and query is returned
    without calling the transport. Status 429 is retried until three attempts
    have been stored. Any other status is stored once. ``sleeper`` receives
    the ``Retry-After`` delay, or 1 second when that header is missing.
    """
    quoted = {name: quote(value, safe="") for name, value in path_params.items()}
    url_path = format_path(endpoint_key, **quoted)
    cached = _cached_receipt(ledger, run_id, endpoint_key, url_path, query)
    if cached is not None:
        return cached

    wait = sleeper if sleeper is not None else time.sleep
    last: Receipt | None = None
    for attempt in range(3):
        started = time.perf_counter()
        result = fetch(
            endpoint_key,
            path_params=path_params,
            query=query,
            settings=settings,
            transport=transport,
        )
        latency_ms = max(0, int((time.perf_counter() - started) * 1000))
        parsed, error = _interpret_body(result)
        body = canonical_json(parsed)
        source: Literal["mcp", "rest"] = "rest"
        tagged = getattr(transport, "last_source", None) if transport is not None else None
        if tagged in ("mcp", "rest"):
            source = tagged
        draft = ReceiptDraft(
            run_id=run_id,
            source=source,
            endpoint_key=endpoint_key,
            method="GET",
            url_path=result.url_path,
            params=dict(query),
            subject=subject,
            plan=settings.coingecko_plan,
            fetched_at=_fetched_at(now),
            latency_ms=latency_ms,
            http_status=result.http_status,
            response_sha256=sha256_hex(body),
            response_bytes=len(body),
            provider_timestamp=None,
            error=error,
        )
        last = ledger.append(draft, body_json=body.decode("utf-8"))
        if result.http_status != 429 or attempt == 2:
            return last
        delay = result.retry_after_s if result.retry_after_s is not None else 1.0
        wait(delay if delay >= 0 else 0.0)
    if last is None:
        raise ClientError("request failed")
    return last


def _cached_receipt(
    ledger: Ledger,
    run_id: str,
    endpoint_key: str,
    url_path: str,
    query: dict[str, str],
) -> Receipt | None:
    wanted = canonical_json(query)
    for receipt in ledger.list_run(run_id):
        if receipt.endpoint_key != endpoint_key or receipt.url_path != url_path:
            continue
        if canonical_json(receipt.params) != wanted:
            continue
        if receipt.error is not None or receipt.http_status is None:
            continue
        if 200 <= receipt.http_status < 300:
            return receipt
    return None


def _interpret_body(result: FetchResult) -> tuple[object, str | None]:
    if result.error is not None:
        return None, "request failed"
    if result.raw == b"":
        if result.http_status is not None and 200 <= result.http_status < 300:
            return None, "response was not JSON"
        return None, None
    try:
        return loads(result.raw), None
    except CanonicalError:
        return result.raw.decode("utf-8", errors="replace"), "response was not JSON"


def _fetched_at(now: datetime) -> str:
    if now.tzinfo is None:
        raise ClientError("now must be timezone-aware")
    stamp = now.astimezone(UTC).replace(microsecond=0)
    return stamp.strftime("%Y-%m-%dT%H:%M:%SZ")


def _split_send(
    sent: tuple[int, bytes] | tuple[int, bytes, float | None],
) -> tuple[int, bytes, float | None]:
    if len(sent) == 2:
        status, content = sent
        return status, content, None
    if len(sent) == 3:
        status, content, retry_after_s = sent
        return status, content, retry_after_s
    raise ClientError("transport returned an invalid result")


def _retry_after_seconds(header_value: str | None) -> float | None:
    if header_value is None:
        return None
    try:
        return float(header_value.strip())
    except ValueError:
        return None

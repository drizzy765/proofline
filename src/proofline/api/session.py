"""Signed session cookie used as the rate-limit key.

The cookie carries a random id plus an HMAC, so a client cannot forge another
client's bucket. When the cookie is absent (server-to-server, third-party
cookie blocked, or local http), the caller is keyed on its IP instead.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets

COOKIE_NAME = "pf_session"
_SECRET = os.environ.get("PROOFLINE_SESSION_SECRET", "").encode() or secrets.token_bytes(32)


def _sign(value: str) -> str:
    mac = hmac.new(_SECRET, value.encode("utf-8"), hashlib.sha256).hexdigest()[:16]
    return f"{value}.{mac}"


def _verify(signed: str) -> str | None:
    value, _, mac = signed.rpartition(".")
    if value == "" or mac == "":
        return None
    expected = hmac.new(_SECRET, value.encode("utf-8"), hashlib.sha256).hexdigest()[:16]
    if not hmac.compare_digest(mac, expected):
        return None
    return value


def new_cookie() -> str:
    """A fresh signed cookie value."""
    return _sign(secrets.token_hex(16))


def read_session(cookies: dict[str, str]) -> str | None:
    """The verified session id from the cookie jar, or None."""
    raw = cookies.get(COOKIE_NAME)
    if not raw:
        return None
    return _verify(raw)


def client_key(request) -> str:
    """A stable limiter key: the signed session, else the client IP."""
    session = read_session(request.cookies)
    if session is not None:
        return f"s:{session}"
    host = request.client.host if request.client is not None else "unknown"
    return f"ip:{host}"

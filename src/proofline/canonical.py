"""Canonical JSON v1 and sha256.

``canonical_json`` is the only JSON encoding used for hashes. ``sha256_hex`` is
the only hash function. Both are deterministic for the same input.

Rejected inputs raise ``CanonicalError``: Python ``float``, non-finite
``Decimal`` (NaN, Infinity), non-string object keys, and JSON constants
``NaN`` / ``Infinity`` passed to ``loads``.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from decimal import Decimal


class CanonicalError(Exception):
    """A value cannot be encoded or parsed as canonical JSON."""


def canonical_json(value: object) -> bytes:
    """Encode ``value`` as UTF-8 canonical JSON.

    Object keys sort by Unicode code point. Arrays keep their order. Numbers
    are the shortest exact decimal: no exponent, no trailing zeros, and ``-0``
    becomes ``0``. Strings use minimal escaping (``ensure_ascii=False``).
    """
    return _encode(value).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    """Return the lowercase hex SHA-256 of ``data``."""
    return hashlib.sha256(data).hexdigest()


def loads(data: str | bytes) -> object:
    """Parse JSON. Fractions become ``Decimal``. Integers stay ``int``.

    ``NaN`` and ``Infinity`` raise ``CanonicalError``. Fractions are not
    normalized: ``loads("1.50")`` is ``Decimal("1.50")``.
    """

    def reject_constant(token: str) -> object:
        raise CanonicalError(f"non-finite JSON number: {token}")

    try:
        return json.loads(
            data,
            parse_float=Decimal,
            parse_int=int,
            parse_constant=reject_constant,
        )
    except CanonicalError:
        raise
    except json.JSONDecodeError as exc:
        raise CanonicalError("invalid JSON") from exc


def _encode(value: object) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        raise CanonicalError("float values are rejected")
    if isinstance(value, Decimal):
        return _encode_decimal(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    if isinstance(value, Mapping):
        return _encode_object(value)
    if isinstance(value, Sequence) and not isinstance(value, (bytes, bytearray)):
        return "[" + ",".join(_encode(item) for item in value) + "]"
    raise CanonicalError(f"unsupported value type: {type(value).__name__}")


def _encode_object(value: Mapping[object, object]) -> str:
    keys: list[str] = []
    for key in value:
        if not isinstance(key, str):
            raise CanonicalError("object keys must be strings")
        keys.append(key)
    parts = [
        json.dumps(key, ensure_ascii=False, separators=(",", ":")) + ":" + _encode(value[key])
        for key in sorted(keys)
    ]
    return "{" + ",".join(parts) + "}"


def _encode_decimal(value: Decimal) -> str:
    if not value.is_finite():
        raise CanonicalError("non-finite decimal")
    rendered = format(value, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    if rendered in {"", "-0", "+0"}:
        return "0"
    return rendered

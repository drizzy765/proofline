"""Golden vectors for canonical JSON."""

from __future__ import annotations

import hashlib
from decimal import Decimal

import pytest

from proofline.canonical import CanonicalError, canonical_json, loads, sha256_hex


def test_object_keys_sort_by_code_point() -> None:
    assert canonical_json({"b": 1, "a": 2}) == b'{"a":2,"b":1}'


def test_unicode_is_not_escaped() -> None:
    assert canonical_json({"n": "é"}) == '{"n":"é"}'.encode()


def test_big_integer_has_no_exponent() -> None:
    assert canonical_json(10**30) == b"1000000000000000000000000000000"


def test_decimal_strips_trailing_zeros_and_negative_zero() -> None:
    assert canonical_json(Decimal("1.50")) == b"1.5"
    assert canonical_json(Decimal("100.00")) == b"100"
    assert canonical_json(Decimal("-0")) == b"0"
    assert canonical_json(Decimal("1E-7")) == b"0.0000001"


def test_nested_array_keeps_order() -> None:
    payload = {"z": [Decimal("1.0"), {"b": 1, "a": 2}]}
    assert canonical_json(payload) == b'{"z":[1,{"a":2,"b":1}]}'


def test_same_input_produces_the_same_bytes() -> None:
    payload = {"b": [Decimal("2.50"), "é"], "a": 1}
    assert canonical_json(payload) == canonical_json(payload)


def test_nan_infinity_and_float_are_rejected() -> None:
    with pytest.raises(CanonicalError):
        canonical_json(Decimal("NaN"))
    with pytest.raises(CanonicalError):
        canonical_json(Decimal("Infinity"))
    with pytest.raises(CanonicalError):
        canonical_json(1.5)


def test_sha256_hex_is_lowercase() -> None:
    digest = sha256_hex(b"abc")
    assert digest == hashlib.sha256(b"abc").hexdigest()
    assert digest == digest.lower()


def test_loads_uses_decimal_for_fractions_and_rejects_nan() -> None:
    assert loads("1.50") == Decimal("1.50")
    assert loads("10") == 10
    with pytest.raises(CanonicalError):
        loads("NaN")

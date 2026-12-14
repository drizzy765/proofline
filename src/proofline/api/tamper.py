"""Build a one-digit copy of a bundle. The stored file is not written."""

from __future__ import annotations

import copy
from collections.abc import Mapping
from typing import Any

from proofline.bundle import bundle_hash


class TamperError(Exception):
    """The copy could not be built. The message has no claim values."""


def tamper_copy(document: Mapping[str, Any]) -> dict[str, Any]:
    """Return a copy with one receipt digit flipped and ``bundle_hash`` recomputed.

    The flipped claim is the first receipt-bound claim whose metric is not
    ``holder_share_pct``. The excerpt with the same receipt id and field path
    is flipped the same way. Calc claims and the anchor stay as they were.
    Raises ``TamperError`` when that claim or its excerpt is missing.
    """
    if not isinstance(document, Mapping):
        raise TamperError("bundle is not an object")
    cloned: dict[str, Any] = copy.deepcopy(dict(document))
    claim = _first_safe_claim(cloned)
    original = claim.get("value")
    if not isinstance(original, str):
        raise TamperError("claim value is missing")
    flipped = _flip_last_digit(original)
    claim["value"] = flipped
    _flip_excerpt(cloned, claim, original, flipped)
    cloned["bundle_hash"] = bundle_hash(cloned)
    return cloned


def tamper_visible_copy(document: Mapping[str, Any]) -> dict[str, Any]:
    """Return a copy whose displayed price changes by one digit.

    The third significant digit of the first safe receipt claim is advanced
    by one, and the matching excerpt is changed the same way. The stored file
    is never written. Raises ``TamperError`` when that claim is missing.
    """
    if not isinstance(document, Mapping):
        raise TamperError("bundle is not an object")
    cloned: dict[str, Any] = copy.deepcopy(dict(document))
    claim = _first_safe_claim(cloned)
    original = claim.get("value")
    if not isinstance(original, str):
        raise TamperError("claim value is missing")
    flipped = _flip_third_significant_digit(original)
    claim["value"] = flipped
    _flip_excerpt(cloned, claim, original, flipped)
    cloned["bundle_hash"] = bundle_hash(cloned)
    return cloned


def _flip_third_significant_digit(value: str) -> str:
    chars = list(value)
    started = False
    significant = 0
    for index, char in enumerate(chars):
        if not char.isdigit():
            continue
        if not started:
            if char == "0":
                continue
            started = True
        significant += 1
        if significant == 3:
            chars[index] = str((int(char) + 1) % 10)
            return "".join(chars)
    raise TamperError("claim has fewer than three significant digits")


def _first_safe_claim(document: dict[str, Any]) -> dict[str, Any]:
    report = document.get("report")
    if not isinstance(report, dict):
        raise TamperError("report is missing")
    claims = report.get("claims")
    if not isinstance(claims, list):
        raise TamperError("claims are missing")
    for claim in claims:
        if not isinstance(claim, dict):
            raise TamperError("claim is not an object")
        binding = claim.get("binding")
        if not isinstance(binding, dict):
            raise TamperError("binding is missing")
        if binding.get("kind") != "receipt" or claim.get("metric") == "holder_share_pct":
            continue
        return claim
    raise TamperError("no receipt claim can be flipped")


def _flip_excerpt(
    document: dict[str, Any],
    claim: dict[str, Any],
    original: str,
    flipped: str,
) -> None:
    binding = claim["binding"]
    receipt_id = binding.get("receipt_id")
    path = binding.get("field_path")
    if not isinstance(receipt_id, str) or not isinstance(path, str):
        raise TamperError("binding is missing")
    receipts = document.get("receipts")
    if not isinstance(receipts, list):
        raise TamperError("receipts are missing")
    for receipt in receipts:
        if not isinstance(receipt, dict) or receipt.get("receipt_id") != receipt_id:
            continue
        excerpts = receipt.get("excerpts")
        if not isinstance(excerpts, list):
            raise TamperError("excerpt is missing")
        for excerpt in excerpts:
            if (
                isinstance(excerpt, dict)
                and excerpt.get("path") == path
                and excerpt.get("value") == original
            ):
                excerpt["value"] = flipped
                return
        raise TamperError("excerpt is missing")
    raise TamperError("receipt is missing")


def _flip_last_digit(value: str) -> str:
    chars = list(value)
    for index in range(len(chars) - 1, -1, -1):
        if chars[index].isdigit():
            chars[index] = "0" if chars[index] != "0" else "1"
            flipped = "".join(chars)
            if flipped == value:
                break
            return flipped
    raise TamperError("claim has no digit")

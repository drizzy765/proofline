"""V1 schema and V2 bundle hash. The on-disk bundle is not modified."""

from __future__ import annotations

import json
from pathlib import Path

from proofline.verifier.verify import verify

_BUNDLE = (
    Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "solana" / "devnet-bundle.json"
)


def test_matching_hash_passes_v2() -> None:
    before = _BUNDLE.read_bytes()
    document = json.loads(before)
    result = verify(document, offline=True)
    step = next(item for item in result.steps if item.id == "V2")
    assert step.status == "ok"
    assert result.status != "TAMPERED"
    assert _BUNDLE.read_bytes() == before


def test_one_digit_excerpt_is_tampered() -> None:
    before = _BUNDLE.read_bytes()
    document = json.loads(before)
    _bump_excerpt(document)
    result = verify(document, offline=True)
    assert result.status == "TAMPERED"
    step = next(item for item in result.steps if item.id == "V2")
    assert step.status == "fail"
    assert _BUNDLE.read_bytes() == before


def test_unknown_schema_is_invalid() -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    document["schema"] = "proofline.bundle/v0"
    result = verify(document, offline=True)
    assert result.status == "INVALID"
    assert result.steps[0].id == "V1"
    assert result.steps[0].status == "fail"


def test_missing_bundle_hash_is_invalid() -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    del document["bundle_hash"]
    result = verify(document, offline=True)
    assert result.status == "INVALID"


def _bump_excerpt(document: dict) -> None:
    for receipt in document["receipts"]:
        for excerpt in receipt.get("excerpts") or []:
            value = excerpt.get("value")
            if isinstance(value, str) and any(char.isdigit() for char in value):
                excerpt["value"] = _bump_digit(value)
                return
    raise AssertionError("no numeric excerpt")


def _bump_digit(value: str) -> str:
    chars = list(value)
    for index in range(len(chars) - 1, -1, -1):
        if chars[index].isdigit():
            chars[index] = "0" if chars[index] != "0" else "1"
            return "".join(chars)
    raise AssertionError("no digit")

"""V4 checks excerpts and calculators. It does not call CoinGecko."""

from __future__ import annotations

import json
from pathlib import Path

from proofline.bundle import bundle_hash
from proofline.verifier.verify import verify

_BUNDLE = (
    Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "solana" / "devnet-bundle.json"
)


def test_devnet_bundle_passes_v4() -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    result = verify(document, offline=True)
    step = next(item for item in result.steps if item.id == "V4")
    assert step.status == "ok"
    assert result.status != "INVALID"


def test_excerpt_that_differs_from_the_claim_is_invalid() -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    _bump_excerpt(document)
    document["bundle_hash"] = bundle_hash(document)
    result = verify(document, offline=True)
    assert result.status == "INVALID"
    step = next(item for item in result.steps if item.id == "V4")
    assert step.status == "fail"
    assert "excerpt" in step.detail


def test_top_n_share_that_differs_from_its_inputs_is_invalid() -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    claim = next(
        item for item in document["report"]["claims"] if item["binding"].get("fn") == "top_n_share"
    )
    claim["value"] = _bump_digit(claim["value"])
    document["bundle_hash"] = bundle_hash(document)
    result = verify(document, offline=True)
    assert result.status == "INVALID"
    step = next(item for item in result.steps if item.id == "V4")
    assert step.status == "fail"
    assert step.detail == "calc mismatch"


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

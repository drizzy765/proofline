"""V3 recomputes receipt hashes and ignores excerpts."""

from __future__ import annotations

import json
from pathlib import Path

from proofline.bundle import bundle_hash
from proofline.verifier.verify import verify

_BUNDLE = (
    Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "solana" / "devnet-bundle.json"
)


def test_devnet_receipts_pass_v3() -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    result = verify(document, offline=True)
    step = next(item for item in result.steps if item.id == "V3")
    assert step.status == "ok"


def test_changed_entry_hash_is_tampered_at_that_seq() -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    original = document["receipts"][0]["entry_hash"]
    document["receipts"][0]["entry_hash"] = "0" if original[-1] != "0" else "1"
    document["receipts"][0]["entry_hash"] = original[:-1] + document["receipts"][0]["entry_hash"]
    document["bundle_hash"] = bundle_hash(document)
    result = verify(document, offline=True)
    assert result.status == "TAMPERED"
    step = next(item for item in result.steps if item.id == "V3")
    assert step.status == "fail"
    assert "seq 0" in step.detail


def test_excerpts_are_not_part_of_the_receipt_hash() -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    _bump_excerpt(document)
    document["bundle_hash"] = bundle_hash(document)
    result = verify(document, offline=True)
    step = next(item for item in result.steps if item.id == "V3")
    assert step.status == "ok"
    assert result.status == "INVALID"


def _bump_excerpt(document: dict) -> None:
    for receipt in document["receipts"]:
        for excerpt in receipt.get("excerpts") or []:
            value = excerpt.get("value")
            if isinstance(value, str) and any(char.isdigit() for char in value):
                chars = list(value)
                for index in range(len(chars) - 1, -1, -1):
                    if chars[index].isdigit():
                        chars[index] = "0" if chars[index] != "0" else "1"
                        excerpt["value"] = "".join(chars)
                        return
    raise AssertionError("no numeric excerpt")

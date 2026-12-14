"""One-digit copy. Verify fails at V5 against the recorded mainnet transaction."""

from __future__ import annotations

import json
from pathlib import Path

from proofline.api.tamper import tamper_copy, tamper_visible_copy
from proofline.bundle import bundle_hash
from proofline.solana.rpc import RpcError
from proofline.verifier.verify import verify

_ROOT = Path(__file__).resolve().parents[1]
_BUNDLE = _ROOT / "examples" / "bundles" / "bonk-2026-12-05.json"
_TX = _ROOT / "tests" / "fixtures" / "solana" / "mainnet-memo-tx.json"


class _Replay:
    def __init__(self, result: object) -> None:
        self._result = result
        self.calls = 0

    def call(self, method: str, params: list[object]) -> object:
        self.calls += 1
        if method != "getTransaction":
            raise RpcError("rpc request failed")
        return self._result


def test_copy_reaches_v5_and_leaves_the_file_unchanged() -> None:
    before = _BUNDLE.read_bytes()
    document = json.loads(before)
    tx = json.loads(_TX.read_text(encoding="utf-8"))
    copy = tamper_copy(document)
    assert bundle_hash(copy) == copy["bundle_hash"]
    assert copy["bundle_hash"] != document["bundle_hash"]
    assert copy["anchor"] == document["anchor"]
    flipped = _flipped_metric(document, copy)
    assert flipped != "holder_share_pct"
    assert _calc_values(copy) == _calc_values(document)
    replay = _Replay(tx["transaction"])
    result = verify(copy, replay, allowed_signers={tx["signer"]})
    assert result.status == "TAMPERED"
    by_id = {step.id: step for step in result.steps}
    assert [(step.id, step.status) for step in result.steps[:4]] == [
        ("V1", "ok"),
        ("V2", "ok"),
        ("V3", "ok"),
        ("V4", "ok"),
    ]
    assert by_id["V5"].status == "fail"
    assert by_id["V5"].detail == "memo mismatch"
    assert replay.calls == 1
    assert _BUNDLE.read_bytes() == before
    assert document["bundle_hash"] == json.loads(before)["bundle_hash"]


def test_visible_copy_changes_one_digit_and_recomputes_the_hash() -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    copy = tamper_visible_copy(document)
    assert copy["bundle_hash"] == bundle_hash(copy)
    assert copy["bundle_hash"] != document["bundle_hash"]
    assert copy["anchor"] == document["anchor"]
    changed = [
        (before["metric"], before["value"], after["value"])
        for before, after in zip(
            document["report"]["claims"], copy["report"]["claims"], strict=True
        )
        if before["value"] != after["value"]
    ]
    assert len(changed) == 1
    metric, original, tampered = changed[0]
    assert metric != "holder_share_pct"
    assert sum(a != b for a, b in zip(original, tampered, strict=True)) == 1
    receipt_id = next(
        claim["binding"]["receipt_id"]
        for claim in document["report"]["claims"]
        if claim["metric"] == metric
    )
    receipt = next(row for row in copy["receipts"] if row["receipt_id"] == receipt_id)
    assert any(
        excerpt["value"] == tampered for excerpt in receipt["excerpts"]
    )


def _flipped_metric(original: dict, copy: dict) -> str:
    changed = [
        (before["metric"], before["value"] != after["value"])
        for before, after in zip(
            original["report"]["claims"], copy["report"]["claims"], strict=True
        )
        if before["binding"]["kind"] == "receipt"
    ]
    flipped = [metric for metric, did in changed if did]
    assert len(flipped) == 1
    return flipped[0]


def _calc_values(document: dict) -> list[str]:
    return [
        claim["value"]
        for claim in document["report"]["claims"]
        if claim["binding"]["kind"] == "calc"
    ]

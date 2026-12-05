"""In-memory receipt hash chain."""

from __future__ import annotations

import pytest

from proofline.canonical import sha256_hex
from proofline.ledger.models import (
    ChainError,
    ReceiptDraft,
    genesis_prev_hash,
    seal,
    verify_receipts,
)


def _draft(**overrides: object) -> ReceiptDraft:
    body: dict[str, object] = {
        "run_id": "run-1",
        "source": "rest",
        "endpoint_key": "onchain_token",
        "method": "GET",
        "url_path": "/onchain/networks/solana/tokens/mint",
        "params": {},
        "subject": {"type": "solana_mint", "id": "mint"},
        "plan": "analyst",
        "fetched_at": "2026-12-05T00:00:00Z",
        "latency_ms": 10,
        "http_status": 200,
        "response_sha256": "ab" * 32,
        "response_bytes": 4,
        "provider_timestamp": None,
        "error": None,
    }
    body.update(overrides)
    return ReceiptDraft.model_validate(body)


def test_genesis_prev_hash_is_specified_bytes() -> None:
    assert genesis_prev_hash("run-1") == sha256_hex(b"proofline:genesis:run-1")


def test_changing_a_signed_field_changes_entry_hash() -> None:
    prev = genesis_prev_hash("run-1")
    original = seal(_draft(), seq=0, prev_hash=prev)
    changed = seal(_draft(http_status=500), seq=0, prev_hash=prev)

    assert original.entry_hash != changed.entry_hash


def test_entry_hash_is_not_part_of_the_hashed_body() -> None:
    sealed = seal(_draft(), seq=0, prev_hash=genesis_prev_hash("run-1"))
    swapped = sealed.model_copy(update={"entry_hash": "f" * 64})

    report = verify_receipts([swapped])

    assert report.ok is False
    assert report.failing_seq == 0


def test_seq_gap_fails_at_that_seq() -> None:
    first = seal(_draft(), seq=0, prev_hash=genesis_prev_hash("run-1"))
    skipped = seal(_draft(), seq=2, prev_hash=first.entry_hash)

    report = verify_receipts([first, skipped])

    assert report.ok is False
    assert report.failing_seq == 2


def test_prev_hash_must_match_previous_entry() -> None:
    first = seal(_draft(), seq=0, prev_hash=genesis_prev_hash("run-1"))
    broken = seal(_draft(), seq=1, prev_hash="0" * 64)

    report = verify_receipts([first, broken])

    assert report.ok is False
    assert report.failing_seq == 1


def test_two_linked_receipts_verify() -> None:
    first = seal(_draft(), seq=0, prev_hash=genesis_prev_hash("run-1"))
    second = seal(_draft(latency_ms=11), seq=1, prev_hash=first.entry_hash)

    report = verify_receipts([first, second])

    assert report.ok is True
    assert report.failing_seq is None
    with pytest.raises(ChainError):
        verify_receipts([])

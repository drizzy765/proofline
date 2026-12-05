"""SQLite receipt ledger is append-only."""

from __future__ import annotations

import sqlite3

import pytest

from proofline.canonical import canonical_json, sha256_hex
from proofline.ledger.models import LedgerError, ReceiptDraft
from proofline.ledger.store import Ledger


def _draft(run_id: str = "run-1") -> ReceiptDraft:
    return ReceiptDraft.model_validate(
        {
            "run_id": run_id,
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
            "response_bytes": 2,
            "provider_timestamp": None,
            "error": None,
        }
    )


def test_append_assigns_seq_and_chain_verifies(tmp_path) -> None:
    ledger = Ledger(tmp_path / "ledger.sqlite")

    first = ledger.append(_draft())
    second = ledger.append(_draft())

    assert first.seq == 0
    assert second.seq == 1
    assert second.prev_hash == first.entry_hash
    assert ledger.get(first.receipt_id).entry_hash == first.entry_hash
    assert ledger.verify_chain("run-1").ok is True


def test_update_and_delete_are_aborted(tmp_path) -> None:
    path = tmp_path / "ledger.sqlite"
    ledger = Ledger(path)
    saved = ledger.append(_draft())

    raw = sqlite3.connect(path)
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        raw.execute("UPDATE receipts SET entry_hash = ? WHERE seq = 0", ("f" * 64,))
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        raw.execute("DELETE FROM receipts WHERE seq = 0")
    raw.close()

    assert ledger.get(saved.receipt_id).entry_hash == saved.entry_hash


def test_corrupted_entry_hash_fails_verify(tmp_path) -> None:
    path = tmp_path / "ledger.sqlite"
    ledger = Ledger(path)
    ledger.append(_draft())

    raw = sqlite3.connect(path)
    raw.execute("DROP TRIGGER receipts_no_update")
    raw.execute("UPDATE receipts SET entry_hash = ? WHERE seq = 0", ("0" * 64,))
    raw.commit()
    raw.close()

    report = ledger.verify_chain("run-1")

    assert report.ok is False
    assert report.failing_seq == 0


def _with_body(body: str, **overrides: object) -> ReceiptDraft:
    encoded = body.encode("utf-8")
    draft = _draft()
    changes: dict[str, object] = {
        "response_sha256": sha256_hex(encoded),
        "response_bytes": len(encoded),
    }
    changes.update(overrides)
    return draft.model_copy(update=changes)


def test_append_stores_the_body_with_the_receipt(tmp_path) -> None:
    body = canonical_json({"z": 1, "a": "1.50"}).decode("utf-8")
    ledger = Ledger(tmp_path / "ledger.sqlite")

    saved = ledger.append(_with_body(body), body_json=body)

    assert ledger.get_body(saved.response_sha256) == body
    assert ledger.get(saved.receipt_id).http_status == 200


def test_body_hash_mismatch_writes_nothing(tmp_path) -> None:
    ledger = Ledger(tmp_path / "ledger.sqlite")

    with pytest.raises(LedgerError, match="does not match"):
        ledger.append(_draft(), body_json="null")

    with pytest.raises(Exception, match="empty chain"):
        ledger.verify_chain("run-1")


def test_missing_body_raises(tmp_path) -> None:
    ledger = Ledger(tmp_path / "ledger.sqlite")

    with pytest.raises(LedgerError, match="missing"):
        ledger.get_body("ab" * 32)


def test_null_http_status_seals(tmp_path) -> None:
    body = "null"
    ledger = Ledger(tmp_path / "ledger.sqlite")

    saved = ledger.append(
        _with_body(body, http_status=None, error="request failed"),
        body_json=body,
    )

    assert saved.http_status is None
    assert saved.error == "request failed"
    assert ledger.verify_chain("run-1").ok is True


def test_response_update_and_delete_are_aborted(tmp_path) -> None:
    path = tmp_path / "ledger.sqlite"
    body = "null"
    ledger = Ledger(path)
    saved = ledger.append(_with_body(body), body_json=body)

    raw = sqlite3.connect(path)
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        raw.execute(
            "UPDATE responses SET body_json = ? WHERE response_sha256 = ?",
            ("[]", saved.response_sha256),
        )
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        raw.execute("DELETE FROM responses WHERE response_sha256 = ?", (saved.response_sha256,))
    raw.close()

    assert ledger.get_body(saved.response_sha256) == body

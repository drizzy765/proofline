"""SQLite receipt ledger.

``append`` assigns seq 0, then 1, and so on for one ``run_id``. Triggers
``receipts_no_update`` and ``receipts_no_delete`` abort UPDATE and DELETE with
a message that contains ``append-only``.

``verify_chain`` trusts the ``entry_hash`` column over the copy inside
``receipt_json``. A row whose column was changed no longer matches the
recomputed hash, so the check fails at that seq.

``append(..., body_json=...)`` writes that canonical body in the same
transaction, keyed by ``response_sha256``. The body text must already be the
canonical JSON whose hash is on the draft.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from proofline.canonical import canonical_json, loads, sha256_hex
from proofline.ledger.models import (
    ChainError,
    ChainReport,
    LedgerError,
    Receipt,
    ReceiptDraft,
    genesis_prev_hash,
    seal,
    verify_receipts,
)

_MIGRATION_SQL = "\n".join(
    path.read_text(encoding="utf-8")
    for path in sorted((Path(__file__).resolve().parent / "migrations").glob("*.sql"))
)


class Ledger:
    """Append-only store for one SQLite file."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as conn:
            conn.executescript(_MIGRATION_SQL)

    def append(self, draft: ReceiptDraft, *, body_json: str | None = None) -> Receipt:
        """Seal the next receipt for ``draft.run_id`` and insert it.

        When ``body_json`` is set, it is stored in the same transaction.
        Raises ``LedgerError`` when the hash does not match, or when that
        hash is already stored with different bytes. A mismatch writes nothing.
        """
        if body_json is not None:
            digest = sha256_hex(body_json.encode("utf-8"))
            if digest != draft.response_sha256:
                raise LedgerError("response_sha256 does not match the stored body")
        with self._connection() as conn:
            row = conn.execute(
                """
                SELECT seq, entry_hash
                FROM receipts
                WHERE run_id = ?
                ORDER BY seq DESC
                LIMIT 1
                """,
                (draft.run_id,),
            ).fetchone()
            if row is None:
                seq = 0
                prev_hash = genesis_prev_hash(draft.run_id)
            else:
                seq = int(row[0]) + 1
                prev_hash = str(row[1])
            receipt = seal(draft, seq=seq, prev_hash=prev_hash)
            if body_json is not None:
                _insert_body(conn, draft.response_sha256, body_json)
            payload = canonical_json(
                receipt.model_dump(mode="json", by_alias=True)
            ).decode("utf-8")
            conn.execute(
                """
                INSERT INTO receipts (run_id, seq, receipt_json, entry_hash)
                VALUES (?, ?, ?, ?)
                """,
                (receipt.run_id, receipt.seq, payload, receipt.entry_hash),
            )
            return receipt

    def get(self, receipt_id: str) -> Receipt:
        """Return the receipt whose id is ``<run_id>:<seq>``.

        Raises ``KeyError`` when no row has that id. Raises ``ChainError``
        when ``receipt_id`` has no seq suffix.
        """
        run_id, seq = _split_receipt_id(receipt_id)
        with self._connection() as conn:
            row = conn.execute(
                """
                SELECT receipt_json, entry_hash
                FROM receipts
                WHERE run_id = ? AND seq = ?
                """,
                (run_id, seq),
            ).fetchone()
        if row is None:
            raise KeyError(receipt_id)
        return _receipt_from_row(str(row[0]), str(row[1]))

    def verify_chain(self, run_id: str) -> ChainReport:
        """Recompute the chain stored for ``run_id``.

        Raises ``ChainError`` when the run has no receipts.
        """
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT receipt_json, entry_hash
                FROM receipts
                WHERE run_id = ?
                ORDER BY seq ASC
                """,
                (run_id,),
            ).fetchall()
        receipts = [_receipt_from_row(str(payload), str(entry_hash)) for payload, entry_hash in rows]
        return verify_receipts(receipts)

    def list_run(self, run_id: str) -> list[Receipt]:
        """Return the run's receipts in seq order. An unknown run returns an empty list."""
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT receipt_json, entry_hash
                FROM receipts
                WHERE run_id = ?
                ORDER BY seq ASC
                """,
                (run_id,),
            ).fetchall()
        return [_receipt_from_row(str(payload), str(entry_hash)) for payload, entry_hash in rows]

    def get_body(self, response_sha256: str) -> str:
        """Return the canonical body stored for ``response_sha256``.

        Raises ``LedgerError`` when no row has that hash.
        """
        with self._connection() as conn:
            row = conn.execute(
                "SELECT body_json FROM responses WHERE response_sha256 = ?",
                (response_sha256,),
            ).fetchone()
        if row is None:
            raise LedgerError("response body is missing")
        return str(row[0])

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.path))
        try:
            yield conn
        except Exception:
            conn.rollback()
            raise
        else:
            conn.commit()
        finally:
            conn.close()


def _insert_body(conn: sqlite3.Connection, response_sha256: str, body_json: str) -> None:
    existing = conn.execute(
        "SELECT body_json FROM responses WHERE response_sha256 = ?",
        (response_sha256,),
    ).fetchone()
    if existing is None:
        conn.execute(
            "INSERT INTO responses (response_sha256, body_json) VALUES (?, ?)",
            (response_sha256, body_json),
        )
        return
    if str(existing[0]) != body_json:
        raise LedgerError("response body hash collision")


def _split_receipt_id(receipt_id: str) -> tuple[str, int]:
    run_id, separator, seq_text = receipt_id.rpartition(":")
    if separator == "" or not seq_text.isdigit():
        raise ChainError(f"invalid receipt id: {receipt_id}")
    return run_id, int(seq_text)


def _receipt_from_row(payload: str, entry_hash: str) -> Receipt:
    parsed = loads(payload)
    if not isinstance(parsed, dict):
        raise ChainError("stored receipt is not a JSON object")
    parsed["entry_hash"] = entry_hash
    return Receipt.model_validate(parsed)

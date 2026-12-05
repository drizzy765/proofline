"""SQLite receipt ledger.

``append`` assigns seq 0, then 1, and so on for one ``run_id``. Triggers
``receipts_no_update`` and ``receipts_no_delete`` abort UPDATE and DELETE with
a message that contains ``append-only``.

``verify_chain`` trusts the ``entry_hash`` column over the copy inside
``receipt_json``. A row whose column was changed no longer matches the
recomputed hash, so the check fails at that seq.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from proofline.canonical import canonical_json, loads
from proofline.ledger.models import (
    ChainError,
    ChainReport,
    Receipt,
    ReceiptDraft,
    genesis_prev_hash,
    seal,
    verify_receipts,
)

_MIGRATION_SQL = (
    Path(__file__).resolve().parent / "migrations" / "001_receipts.sql"
).read_text(encoding="utf-8")


class Ledger:
    """Append-only store for one SQLite file."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as conn:
            conn.executescript(_MIGRATION_SQL)

    def append(self, draft: ReceiptDraft) -> Receipt:
        """Seal the next receipt for ``draft.run_id`` and insert it."""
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

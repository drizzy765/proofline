"""Receipt model and the pure hash chain.

``entry_hash`` is ``sha256_hex(canonical_json(receipt))`` with the ``entry_hash``
field removed. Seq 0 ``prev_hash`` is ``sha256_hex(b"proofline:genesis:" + run_id)``.
``verify_receipts`` returns the first failing seq. An empty list raises
``ChainError`` instead of reporting success.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from proofline.canonical import canonical_json, sha256_hex

_HEX64 = r"^[0-9a-f]{64}$"
_SCHEMA = "proofline.receipt/v1"


class ChainError(Exception):
    """The chain cannot be checked, for example because it is empty."""


class LedgerError(Exception):
    """A receipt cannot be stored, or a response body is missing."""


class Subject(BaseModel):
    """Token the receipt is about. A ticker is not a valid subject."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["coingecko_id", "solana_mint", "solana_pool"]
    id: str


class ReceiptDraft(BaseModel):
    """Receipt fields known before seq and hashes are assigned."""

    model_config = ConfigDict(extra="forbid")

    run_id: str
    source: Literal["mcp", "rest"]
    endpoint_key: str
    method: str
    url_path: str
    params: dict[str, Any]
    subject: Subject
    plan: Literal["analyst", "demo"]
    fetched_at: str
    latency_ms: int
    http_status: int | None
    response_sha256: str = Field(pattern=_HEX64)
    response_bytes: int
    provider_timestamp: str | None
    error: str | None


class Receipt(ReceiptDraft):
    """One sealed link in a run's chain."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    schema_version: Literal["proofline.receipt/v1"] = Field(
        default=_SCHEMA,
        alias="schema",
    )
    receipt_id: str
    seq: int = Field(ge=0)
    prev_hash: str = Field(pattern=_HEX64)
    entry_hash: str = Field(pattern=_HEX64)


class ChainReport(BaseModel):
    """Result of checking a chain. ``failing_seq`` is set only when ``ok`` is false."""

    model_config = ConfigDict(extra="forbid")

    ok: bool
    failing_seq: int | None
    detail: str


def genesis_prev_hash(run_id: str) -> str:
    """Prev-hash for seq 0 of ``run_id``."""
    return sha256_hex(b"proofline:genesis:" + run_id.encode("utf-8"))


def seal(draft: ReceiptDraft, *, seq: int, prev_hash: str) -> Receipt:
    """Assign ``receipt_id``, ``seq``, ``prev_hash``, and ``entry_hash``."""
    pending = Receipt.model_validate(
        {
            **draft.model_dump(),
            "schema": _SCHEMA,
            "receipt_id": f"{draft.run_id}:{seq}",
            "seq": seq,
            "prev_hash": prev_hash,
            "entry_hash": "0" * 64,
        }
    )
    return pending.model_copy(update={"entry_hash": _entry_hash(pending)})


def verify_receipts(receipts: list[Receipt]) -> ChainReport:
    """Recompute every link. Return the seq of the first break.

    Raises ``ChainError`` when ``receipts`` is empty.
    """
    if not receipts:
        raise ChainError("empty chain")
    expected_prev = genesis_prev_hash(receipts[0].run_id)
    for index, receipt in enumerate(receipts):
        if receipt.seq != index or receipt.run_id != receipts[0].run_id:
            return ChainReport(ok=False, failing_seq=receipt.seq, detail="seq gap")
        if receipt.prev_hash != expected_prev:
            return ChainReport(ok=False, failing_seq=receipt.seq, detail="prev_hash mismatch")
        if _entry_hash(receipt) != receipt.entry_hash:
            return ChainReport(ok=False, failing_seq=receipt.seq, detail="entry_hash mismatch")
        expected_prev = receipt.entry_hash
    return ChainReport(ok=True, failing_seq=None, detail="ok")


def _entry_hash(receipt: Receipt) -> str:
    body = receipt.model_dump(mode="json", by_alias=True, exclude={"entry_hash"})
    return sha256_hex(canonical_json(body))

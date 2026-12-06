"""Build the evidence bundle whose hash is what the memo transaction anchors.

``bundle_hash`` is the sha256 of the canonical document with ``bundle_hash``
and ``anchor`` removed. Full response bodies are not copied into the bundle.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from proofline.canonical import canonical_json, sha256_hex
from proofline.claims.models import CalcBinding, Memo, ReceiptBinding
from proofline.ledger.models import Receipt


def bundle_document(
    memo: Memo,
    receipts: list[Receipt],
    *,
    catalog_bytes: bytes,
    tolerances_bytes: bytes,
    git_commit: str,
    version: str = "0.1.0",
) -> dict[str, object]:
    """Return a bundle document including ``bundle_hash`` and no anchor yet."""
    ordered = sorted(receipts, key=lambda receipt: receipt.seq)
    body: dict[str, object] = {
        "schema": "proofline.bundle/v1",
        "bundle_id": memo.report_id,
        "created_at": memo.created_at,
        "report": memo.model_dump(mode="json", by_alias=True),
        "receipts": [_receipt_entry(receipt, memo) for receipt in ordered],
        "chain": {
            "run_id": ordered[0].run_id,
            "first_seq": ordered[0].seq,
            "last_seq": ordered[-1].seq,
            "head_hash": ordered[-1].entry_hash,
        },
        "catalog_sha256": sha256_hex(catalog_bytes),
        "tolerances_sha256": sha256_hex(tolerances_bytes),
        "software": {"name": "proofline", "version": version, "git_commit": git_commit},
    }
    body["bundle_hash"] = sha256_hex(canonical_json(body))
    return body


def bundle_hash(document: Mapping[str, Any]) -> str:
    """Recompute the hash. ``anchor`` and the stored ``bundle_hash`` are excluded."""
    body = {key: value for key, value in document.items() if key not in {"bundle_hash", "anchor"}}
    return sha256_hex(canonical_json(body))


def file_bytes(path: Path) -> bytes:
    """Read a catalog or tolerance file as the bytes that were hashed."""
    return path.read_bytes()


def attach_anchor(document: Mapping[str, Any], anchor: Mapping[str, Any]) -> dict[str, Any]:
    """Return a copy that includes ``anchor``. The hash input still excludes it."""
    attached = dict(document)
    attached["anchor"] = dict(anchor)
    return attached


def anchor_from_recorded_tx(tx: Mapping[str, Any]) -> dict[str, Any]:
    """Copy cluster, signature, slot, block time, and signer from a recorded tx.

    Raises ``KeyError`` when one of those fields is absent. Nothing is invented.
    """
    return {
        "cluster": tx["cluster"],
        "signature": tx["signature"],
        "slot": tx["slot"],
        "block_time": tx["block_time"],
        "signer": tx["signer"],
    }


def write_recorded_anchor(bundle_path: Path, tx_path: Path) -> dict[str, Any]:
    """Attach the recorded tx anchor and write the bundle. The hash must already match.

    Raises ``ValueError`` when the fixture is not an object or the hash differs.
    """
    document = json.loads(bundle_path.read_text(encoding="utf-8"))
    tx = json.loads(tx_path.read_text(encoding="utf-8"))
    if not isinstance(document, dict) or not isinstance(tx, dict):
        raise TypeError("recorded fixture is not an object")
    bare = {key: value for key, value in document.items() if key != "anchor"}
    attached = attach_anchor(bare, anchor_from_recorded_tx(tx))
    if attached.get("bundle_hash") != tx["bundle_hash"]:
        raise ValueError("stored bundle hash does not match the recorded transaction")
    if bundle_hash(attached) != tx["bundle_hash"]:
        raise ValueError("recomputed bundle hash does not match the recorded transaction")
    bundle_path.write_text(json.dumps(attached, indent=2) + "\n", encoding="utf-8")
    return attached


def _receipt_entry(receipt: Receipt, memo: Memo) -> dict[str, object]:
    entry = receipt.model_dump(mode="json", by_alias=True)
    entry["excerpts"] = _excerpts(receipt.receipt_id, memo)
    return entry


def _excerpts(receipt_id: str, memo: Memo) -> list[dict[str, str]]:
    excerpts: list[dict[str, str]] = []
    for claim in memo.claims:
        binding = claim.binding
        if isinstance(binding, ReceiptBinding) and binding.receipt_id == receipt_id:
            excerpts.append({"path": binding.field_path, "value": claim.value})
        elif isinstance(binding, CalcBinding):
            continue
    for entity in memo.entities:
        if entity.binding.receipt_id == receipt_id:
            excerpts.append({"path": entity.binding.field_path, "value": entity.name})
    return excerpts

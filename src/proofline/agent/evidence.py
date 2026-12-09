"""Cited field strings taken from stored receipt bodies.

The rows are the evidence a model may copy. This module does not build a memo
and does not invent a value when a path is missing.
"""

from __future__ import annotations

from proofline.canonical import CanonicalError, loads
from proofline.coingecko.catalog import Catalog, PointerError, resolve_pointer
from proofline.ledger.models import LedgerError
from proofline.ledger.store import Ledger


def excerpt_rows(ledger: Ledger, run_id: str, catalog: Catalog) -> list[dict[str, str]]:
    """Return receipt id, path, and the string at that path for each catalog hit."""
    bodies: dict[str, tuple[str, dict[str, object]]] = {}
    for receipt in ledger.list_run(run_id):
        if receipt.error is not None or receipt.http_status is None:
            continue
        if not 200 <= receipt.http_status < 300:
            continue
        try:
            parsed = loads(ledger.get_body(receipt.response_sha256))
        except (LedgerError, CanonicalError):
            continue
        if isinstance(parsed, dict):
            bodies[receipt.endpoint_key] = (receipt.receipt_id, parsed)
    rows: list[dict[str, str]] = []
    for entry in catalog.entries:
        pair = bodies.get(entry.endpoint_key)
        if pair is None:
            continue
        receipt_id, body = pair
        if "{index}" in entry.path:
            prefix = entry.path.split("/{index}", 1)[0]
            try:
                items = resolve_pointer(body, prefix)
            except PointerError:
                continue
            if not isinstance(items, list):
                continue
            for index in range(len(items)):
                path = entry.path.replace("{index}", str(index))
                _add(rows, receipt_id, body, path)
                if entry.subject_echo_path is not None:
                    echo = entry.subject_echo_path.replace("{index}", str(index))
                    _add(rows, receipt_id, body, echo)
            continue
        _add(rows, receipt_id, body, entry.path)
    return rows


def _add(
    rows: list[dict[str, str]],
    receipt_id: str,
    body: dict[str, object],
    path: str,
) -> None:
    try:
        node = resolve_pointer(body, path)
    except PointerError:
        return
    if not isinstance(node, str) or node == "":
        return
    rows.append({"receipt_id": receipt_id, "field_path": path, "value": node})

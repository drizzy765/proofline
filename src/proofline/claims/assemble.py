"""Build one memo from recorded CoinGecko files.

The files are the ones ``record.py`` writes. Bodies are parsed with
``canonical.loads`` and stored on the ledger. This module does not open the
network and does not read the clock. ``fetched_at`` is each file's
``recorded_at``. A tie for the greatest pool reserve raises ``AssembleError``.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import quote

from proofline.canonical import canonical_json, loads, sha256_hex
from proofline.claims.calc import top_n_share
from proofline.claims.models import Memo
from proofline.coingecko.catalog import (
    Catalog,
    CatalogEntry,
    PointerError,
    echo_path,
    resolve_pointer,
)
from proofline.coingecko.endpoints import format_path
from proofline.coingecko.record import mint_calls
from proofline.ledger.models import Receipt, ReceiptDraft, Subject
from proofline.ledger.store import Ledger


class AssembleError(Exception):
    """A recorded file cannot be turned into a memo."""


@dataclass(frozen=True)
class AssembledMemo:
    """Memo plus the shared ``recorded_at`` the caller should pass as ``now``."""

    memo: Memo
    recorded_at: str


def greatest_index(values: list[Decimal]) -> int:
    """Return the only index of the greatest value.

    An empty list, or more than one index sharing that greatest value, raises
    ``AssembleError``.
    """
    if not values:
        raise AssembleError("pool reserves are missing")
    best = max(values)
    matches = [index for index, value in enumerate(values) if value == best]
    if len(matches) != 1:
        raise AssembleError("pool reserves tie")
    return matches[0]


def assemble_recorded_memo(
    recorded_dir: Path,
    ledger: Ledger,
    catalog: Catalog,
    *,
    mint: str,
    run_id: str,
    plan: str = "analyst",
) -> AssembledMemo:
    """Append one receipt per recorded call and return the six-line memo.

    Receipt order follows ``mint_calls``. Every receipt subject is the queried
    mint. The pool claim subject is the pool address on the chosen row.
    """
    recorded_at = append_recorded_receipts(
        recorded_dir,
        ledger,
        mint=mint,
        run_id=run_id,
        plan=plan,
    )
    memo = memo_from_ledger(
        ledger,
        catalog,
        mint=mint,
        run_id=run_id,
        recorded_at=recorded_at,
    )
    return AssembledMemo(memo=memo, recorded_at=recorded_at)


def append_recorded_receipts(
    recorded_dir: Path,
    ledger: Ledger,
    *,
    mint: str,
    run_id: str,
    plan: str = "analyst",
) -> str:
    """Store one receipt per recorded call. Returns the shared ``recorded_at``."""
    if plan not in {"analyst", "demo"}:
        raise AssembleError("plan is not analyst or demo")
    stamps: list[str] = []
    subject = Subject(type="solana_mint", id=mint)
    for endpoint_key, path_params, query in mint_calls(mint):
        document = _load_document(recorded_dir / f"{mint}-{endpoint_key}.json")
        stamp, body = _checked_document(document, endpoint_key, path_params, query)
        stamps.append(stamp)
        encoded = canonical_json(body)
        ledger.append(
            ReceiptDraft(
                run_id=run_id,
                source="rest",
                endpoint_key=endpoint_key,
                method="GET",
                url_path=_expected_path(endpoint_key, path_params),
                params=dict(query),
                subject=subject,
                plan=plan,  # type: ignore[arg-type]
                fetched_at=stamp,
                latency_ms=0,
                http_status=_status(document),
                response_sha256=sha256_hex(encoded),
                response_bytes=len(encoded),
                provider_timestamp=None,
                error=None,
            ),
            body_json=encoded.decode("utf-8"),
        )
    return _one_stamp(stamps)


def memo_from_ledger(
    ledger: Ledger,
    catalog: Catalog,
    *,
    mint: str,
    run_id: str,
    recorded_at: str,
) -> Memo:
    """Build the six-line memo from receipts already stored for ``run_id``."""
    stored: dict[str, tuple[Receipt, dict[str, object]]] = {}
    for receipt in ledger.list_run(run_id):
        parsed = loads(ledger.get_body(receipt.response_sha256))
        if not isinstance(parsed, dict):
            raise AssembleError("recording body is not an object")
        stored[receipt.endpoint_key] = (receipt, parsed)
    if not stored:
        raise AssembleError("receipts are missing")
    return _memo(stored, catalog, mint=mint, run_id=run_id, recorded_at=recorded_at)


def _memo(
    stored: dict[str, tuple[Receipt, dict[str, object]]],
    catalog: Catalog,
    *,
    mint: str,
    run_id: str,
    recorded_at: str,
) -> Memo:
    token_receipt, token_body = stored["onchain_token"]
    pools_receipt, pools_body = stored["onchain_token_pools"]
    holders_receipt, holders_body = stored["onchain_top_holders"]
    info_receipt, info_body = stored["onchain_token_info"]
    mint_subject = {"type": "solana_mint", "id": mint}
    price = _field_claim(
        "c1", _entry(catalog, "price_usd"), token_body, token_receipt, mint_subject
    )
    market_cap = _field_claim(
        "c2", _entry(catalog, "market_cap_usd"), token_body, token_receipt, mint_subject
    )
    fdv = _field_claim("c3", _entry(catalog, "fdv_usd"), token_body, token_receipt, mint_subject)
    pool_entry = _entry(catalog, "pool_liquidity_usd")
    pool_claim = _pool_claim(pool_entry, pools_body, pools_receipt)
    holder_entry = _entry(catalog, "holder_share_pct")
    holder_claims = _holder_claims(holder_entry, holders_body, holders_receipt, mint_subject)
    share = _share_claim(holder_claims, mint_subject, holder_claims[0]["as_of"])
    entity = _honeypot(catalog, info_body, info_receipt, mint_subject)
    return Memo.model_validate(
        {
            "schema": "proofline.memo/v1",
            "report_id": "hand-built",
            "run_id": run_id,
            "created_at": recorded_at,
            "input": {"kind": "solana_mint", "raw": mint},
            "resolution": {"status": "mint_given", "search_receipt_id": None, "candidates": []},
            "subject": mint_subject,
            "model": {"name": "hand-built", "provider": "proofline"},
            "lines": [
                {"line_id": "price_usd", "status": "bound", "claim_id": "c1"},
                {"line_id": "market_cap_usd", "status": "bound", "claim_id": "c2"},
                {"line_id": "fdv_usd", "status": "bound", "claim_id": "c3"},
                {"line_id": "pool_liquidity_usd", "status": "bound", "claim_id": "c4"},
                {"line_id": "top_holder_concentration", "status": "bound", "claim_id": "c5"},
                {
                    "line_id": "security_flag",
                    "status": "bound",
                    "claim_id": None,
                    "entity_id": "e1",
                },
            ],
            "claims": [price, market_cap, fdv, pool_claim, *holder_claims, share],
            "entities": [entity],
            "unavailable": [],
        }
    )


def _pool_claim(
    entry: CatalogEntry,
    body: dict[str, object],
    receipt: Receipt,
) -> dict[str, object]:
    rows = _rows(body, entry)
    reserves: list[Decimal] = []
    for index in range(len(rows)):
        raw = _string_field(body, _concrete(entry.path, index))
        try:
            reserves.append(Decimal(raw))
        except InvalidOperation as exc:
            raise AssembleError("pool reserve is not decimal") from exc
    index = greatest_index(reserves)
    path = _concrete(entry.path, index)
    echoed = _echo(entry, path, body)
    return _field_claim(
        "c4",
        entry,
        body,
        receipt,
        {"type": "solana_pool", "id": echoed},
        path=path,
    )


def _holder_claims(
    entry: CatalogEntry,
    body: dict[str, object],
    receipt: Receipt,
    subject: dict[str, str],
) -> list[dict[str, object]]:
    rows = _rows(body, entry)
    if not rows:
        raise AssembleError("holder rows are missing")
    claims: list[dict[str, object]] = []
    for index in range(len(rows)):
        claims.append(
            _field_claim(
                f"h{index + 1}",
                entry,
                body,
                receipt,
                subject,
                path=_concrete(entry.path, index),
            )
        )
    return claims


def _share_claim(
    holder_claims: list[dict[str, object]],
    subject: dict[str, str],
    as_of: str,
) -> dict[str, object]:
    shares = [Decimal(str(claim["value"])) for claim in holder_claims]
    total = canonical_json(top_n_share(shares)).decode("utf-8")
    return {
        "claim_id": "c5",
        "metric": "top_n_share_pct",
        "value": total,
        "unit": "percent",
        "subject": subject,
        "as_of": as_of,
        "binding": {
            "kind": "calc",
            "fn": "top_n_share",
            "fn_version": "v1",
            "inputs": [str(claim["claim_id"]) for claim in holder_claims],
            "roles": ["share"] * len(holder_claims),
            "n": len(holder_claims),
        },
    }


def _honeypot(
    catalog: Catalog,
    body: dict[str, object],
    receipt: Receipt,
    subject: dict[str, str],
) -> dict[str, object]:
    entry = _entry(catalog, "is_honeypot")
    node = _string_field(body, entry.path)
    if entry.labels.get(node) is None:
        raise AssembleError("security label is not in the catalog")
    return {
        "entity_id": "e1",
        "name": entry.labels[node],
        "subject": subject,
        "binding": {
            "kind": "receipt",
            "receipt_id": receipt.receipt_id,
            "field_path": entry.path,
        },
    }


def _field_claim(
    claim_id: str,
    entry: CatalogEntry,
    body: dict[str, object],
    receipt: Receipt,
    subject: dict[str, str],
    *,
    path: str | None = None,
) -> dict[str, object]:
    field_path = entry.path if path is None else path
    as_of = receipt.fetched_at
    if entry.provider_timestamp_path is not None:
        as_of = _string_field(body, entry.provider_timestamp_path)
    return {
        "claim_id": claim_id,
        "metric": entry.metric,
        "value": _string_field(body, field_path),
        "unit": entry.unit,
        "subject": subject,
        "as_of": as_of,
        "binding": {
            "kind": "receipt",
            "receipt_id": receipt.receipt_id,
            "field_path": field_path,
        },
    }


def _entry(catalog: Catalog, metric: str) -> CatalogEntry:
    found = [entry for entry in catalog.entries if entry.metric == metric]
    if len(found) != 1:
        raise AssembleError(f"catalog metric is missing: {metric}")
    return found[0]


def _rows(body: dict[str, object], entry: CatalogEntry) -> list[object]:
    marker = "/{index}"
    if marker not in entry.path:
        raise AssembleError("catalog path has no index")
    try:
        rows = resolve_pointer(body, entry.path.split(marker, 1)[0])
    except PointerError as exc:
        raise AssembleError("cited list is missing") from exc
    if not isinstance(rows, list) or not rows:
        raise AssembleError("cited list is missing")
    return rows


def _echo(entry: CatalogEntry, path: str, body: dict[str, object]) -> str:
    echoed_path = echo_path(entry, path)
    if echoed_path is None:
        raise AssembleError("pool echo path is missing")
    return _string_field(body, echoed_path)


def _concrete(pattern: str, index: int) -> str:
    return pattern.replace("{index}", str(index))


def _string_field(body: dict[str, object], pointer: str) -> str:
    try:
        node = resolve_pointer(body, pointer)
    except PointerError as exc:
        raise AssembleError(f"cited field is missing: {pointer}") from exc
    if not isinstance(node, str) or node == "":
        raise AssembleError(f"cited field is not a string: {pointer}")
    return node


def _load_document(path: Path) -> dict[str, object]:
    parsed = loads(path.read_text(encoding="utf-8"))
    if not isinstance(parsed, dict):
        raise AssembleError("recording is not an object")
    return parsed


def _checked_document(
    document: dict[str, object],
    endpoint_key: str,
    path_params: dict[str, str],
    query: dict[str, str],
) -> tuple[str, dict[str, object]]:
    if document.get("label") != "recorded":
        raise AssembleError("recording is not labelled recorded")
    if document.get("endpoint_key") != endpoint_key:
        raise AssembleError("recording endpoint does not match")
    if document.get("params") != query:
        raise AssembleError("recording params do not match the call")
    if document.get("url_path") != _expected_path(endpoint_key, path_params):
        raise AssembleError("recording path does not match the call")
    if document.get("error") is not None:
        raise AssembleError("recording did not succeed")
    stamp = document.get("recorded_at")
    body = document.get("body")
    if not isinstance(stamp, str) or stamp == "":
        raise AssembleError("recorded_at is missing")
    if not isinstance(body, dict):
        raise AssembleError("recording body is not an object")
    return stamp, body


def _status(document: dict[str, object]) -> int:
    status = document.get("http_status")
    if isinstance(status, bool) or not isinstance(status, int):
        raise AssembleError("recording status is missing")
    if status < 200 or status >= 300:
        raise AssembleError("recording did not succeed")
    return status


def _expected_path(endpoint_key: str, path_params: dict[str, str]) -> str:
    quoted = {name: quote(value, safe="") for name, value in path_params.items()}
    return format_path(endpoint_key, **quoted)


def _one_stamp(stamps: list[str]) -> str:
    if len(set(stamps)) != 1:
        raise AssembleError("recorded_at differs across files")
    return stamps[0]

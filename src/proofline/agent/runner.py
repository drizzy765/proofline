"""Run one memo from a mint or a ticker.

Replay reads saved receipt files and does not call CoinGecko or a model.
A live run reads settings inside the clients. Keys are not written onto the run.
An ambiguous ticker stores the search receipt and stops with no claims.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from proofline.agent.evidence import excerpt_rows
from proofline.agent.llm import LlmError, LlmTransport, complete, load_llm_settings, parse_memo
from proofline.agent.prompts import SYSTEM_PROMPT
from proofline.agent.resolve import (
    ResolveError,
    classify,
    coins_from_search,
    load_search_file,
    resolution_for,
    search_path,
)
from proofline.agent.store import BlockItem, RunNotFound, RunRecord, RunStore
from proofline.bundle import bundle_document, file_bytes
from proofline.canonical import CanonicalError, canonical_json, loads, sha256_hex
from proofline.claims.assemble import (
    AssembleError,
    append_recorded_receipts,
    memo_from_ledger,
)
from proofline.claims.models import Memo, ReceiptBinding
from proofline.coingecko.catalog import PointerError, load_catalog, resolve_pointer
from proofline.coingecko.client import ClientError, Transport, call, fetch
from proofline.coingecko.record import mint_calls
from proofline.config import ConfigError, Settings, load_settings
from proofline.firewall.engine import check
from proofline.ledger.models import LedgerError, Subject
from proofline.ledger.store import Ledger
from proofline.verifier.tolerances import load_tolerances

_ROOT = Path(__file__).resolve().parents[3]
Mutate = Callable[[dict[str, object]], None]


class RunError(Exception):
    """The run cannot continue. The message has no secrets."""


def create_run(
    store: RunStore,
    query: str,
    *,
    replay: bool,
    now: datetime,
) -> RunRecord:
    """Store a run at the fetching step. Raises ``ResolveError`` for an empty query."""
    kind, text = classify(query)
    run = RunRecord(
        id=str(uuid4()),
        query=text,
        kind=kind,
        replay=replay,
        stage="fetching",
        created_at=_stamp(now),
    )
    store.save(run)
    return run


def advance(
    store: RunStore,
    run_id: str,
    *,
    recorded_dir: Path,
    now: datetime,
    mutate: Mutate | None = None,
    transport: Transport | None = None,
    llm_transport: LlmTransport | None = None,
    settings: Settings | None = None,
) -> RunRecord:
    """Move one step: Fetching, then Writing, then Checking.

    A finished run is returned unchanged. Any failure becomes outcome ``error``
    or a firewall block. The exception text is not kept, except ``RunError``
    messages written for this module.
    """
    run = store.load(run_id)
    if run.stage == "done":
        return run
    try:
        if run.stage == "fetching":
            return _fetch(
                store,
                run,
                recorded_dir=recorded_dir,
                now=now,
                transport=transport,
                settings=settings,
            )
        if run.stage == "writing":
            return _write(store, run, llm_transport=llm_transport)
        return _check(store, run, mutate=mutate)
    except RunError as exc:
        return _fail(store, run_id, str(exc))
    except Exception:  # noqa: BLE001 -- fail closed, and the text may repeat a key
        return _fail(store, run_id, "the run failed")


def run_all(
    store: RunStore,
    query: str,
    *,
    replay: bool,
    recorded_dir: Path,
    now: datetime,
    mutate: Mutate | None = None,
    transport: Transport | None = None,
    llm_transport: LlmTransport | None = None,
    settings: Settings | None = None,
) -> RunRecord:
    """Create a run and walk every step. ``mutate`` edits the memo before the firewall."""
    run = create_run(store, query, replay=replay, now=now)
    while run.stage != "done":
        run = advance(
            store,
            run.id,
            recorded_dir=recorded_dir,
            now=now,
            mutate=mutate,
            transport=transport,
            llm_transport=llm_transport,
            settings=settings,
        )
    return run


def _fetch(
    store: RunStore,
    run: RunRecord,
    *,
    recorded_dir: Path,
    now: datetime,
    transport: Transport | None,
    settings: Settings | None,
) -> RunRecord:
    if run.replay:
        if run.kind == "ticker":
            return _fetch_replay_ticker(store, run, recorded_dir)
        return _fetch_replay_mint(store, run, recorded_dir)
    _require_model()
    loaded = settings if settings is not None else _require_coingecko()
    if run.kind == "ticker":
        return _fetch_live_ticker(store, run, now=now, transport=transport, settings=loaded)
    return _fetch_live_mint(store, run, now=now, transport=transport, settings=loaded)


def _fetch_replay_mint(store: RunStore, run: RunRecord, recorded_dir: Path) -> RunRecord:
    ledger = store.ledger(run.id)
    try:
        recorded_at = append_recorded_receipts(
            recorded_dir,
            ledger,
            mint=run.query,
            run_id=run.id,
        )
    except (AssembleError, OSError):
        return _fail(store, run.id, "No saved receipts for that mint.")
    run.recorded_at = recorded_at
    run.subject_id = run.query
    run.stage = "writing"
    store.save(run)
    return run


def _fetch_replay_ticker(store: RunStore, run: RunRecord, recorded_dir: Path) -> RunRecord:
    try:
        path = search_path(recorded_dir, run.query)
        label, recorded_at, body = load_search_file(path, run.query)
        candidates = coins_from_search(body)
    except ResolveError as exc:
        return _fail(store, run.id, str(exc))
    status = resolution_for(candidates)
    if status == "resolved":
        mint = candidates[0].solana_mint
        if mint is None:
            return _fail(store, run.id, "No Solana mint in that search receipt.")
        run.search_receipt_id = _save_search(store, run, label, recorded_at, body)
        run.query = mint
        run.kind = "solana_mint"
        store.save(run)
        return _fetch_replay_mint(store, run, recorded_dir)
    return _finish_search(store, run, status, candidates, label, recorded_at, body)


def _fetch_live_mint(
    store: RunStore,
    run: RunRecord,
    *,
    now: datetime,
    transport: Transport | None,
    settings: Settings,
) -> RunRecord:
    ledger = store.ledger(run.id)
    subject = Subject(type="solana_mint", id=run.query)
    try:
        for endpoint_key, path_params, query in mint_calls(run.query):
            call(
                endpoint_key,
                path_params=path_params,
                query=query,
                subject=subject,
                run_id=run.id,
                ledger=ledger,
                settings=settings,
                now=now,
                transport=transport,
            )
    except ClientError:
        return _fail(store, run.id, "the CoinGecko call failed")
    run.recorded_at = _stamp(now)
    run.subject_id = run.query
    run.stage = "writing"
    store.save(run)
    return run


def _fetch_live_ticker(
    store: RunStore,
    run: RunRecord,
    *,
    now: datetime,
    transport: Transport | None,
    settings: Settings,
) -> RunRecord:
    try:
        result = fetch(
            "search",
            path_params={},
            query={"query": run.query},
            settings=settings,
            transport=transport,
        )
    except ClientError:
        return _fail(store, run.id, "the CoinGecko call failed")
    if result.error is not None or result.http_status != 200:
        run.outcome = "unresolved"
        run.message = "The search receipt did not succeed."
        run.stage = "done"
        run.recorded_at = _stamp(now)
        store.save(run)
        return run
    try:
        parsed = loads(result.raw)
    except CanonicalError:
        return _fail(store, run.id, "the search receipt could not be read")
    if not isinstance(parsed, dict):
        return _fail(store, run.id, "the search receipt could not be read")
    try:
        candidates = coins_from_search(parsed)
    except ResolveError:
        return _fail(store, run.id, "the search receipt could not be read")
    status = resolution_for(candidates)
    stamp = _stamp(now)
    if status == "resolved":
        mint = candidates[0].solana_mint
        if mint is None:
            return _fail(store, run.id, "No Solana mint in that search receipt.")
        run.search_receipt_id = _save_search(store, run, "rest", stamp, parsed)
        run.query = mint
        run.kind = "solana_mint"
        run.recorded_at = stamp
        store.save(run)
        return _fetch_live_mint(store, run, now=now, transport=transport, settings=settings)
    return _finish_search(store, run, status, candidates, "rest", stamp, parsed)


def _write(
    store: RunStore,
    run: RunRecord,
    *,
    llm_transport: LlmTransport | None,
) -> RunRecord:
    if run.recorded_at is None:
        return _fail(store, run.id, "receipt time is missing")
    ledger = store.ledger(run.id)
    catalog = load_catalog()
    if run.replay:
        try:
            memo = memo_from_ledger(
                ledger,
                catalog,
                mint=run.subject_id or run.query,
                run_id=run.id,
                recorded_at=run.recorded_at,
            )
        except AssembleError:
            return _fail(store, run.id, "saved receipts did not make a memo")
        memo = _as_replay(memo, run.id)
    else:
        try:
            memo = _memo_from_model(store, run, ledger, llm_transport)
        except LlmError as exc:
            return _fail(store, run.id, str(exc))
    _save_memo(store, run.id, memo)
    run.stage = "checking"
    store.save(run)
    return run


def _check(store: RunStore, run: RunRecord, *, mutate: Mutate | None) -> RunRecord:
    if run.recorded_at is None:
        return _fail(store, run.id, "receipt time is missing")
    try:
        document = store.read_document(run.id, "memo.json")
    except RunNotFound:
        return _fail(store, run.id, "the memo is missing")
    if mutate is not None:
        mutate(document)
        _save_raw_memo(store, run.id, document)
    ledger = store.ledger(run.id)
    result = check(
        document,
        ledger,
        load_catalog(),
        load_tolerances(),
        _parse_stamp(run.recorded_at),
    )
    if result.ok:
        try:
            memo = Memo.model_validate(document)
        except ValidationError:
            return _fail(store, run.id, "the memo is missing")
        store.write_document(run.id, "bundle.json", _bundle(memo, ledger))
        run.outcome = "released"
        run.stage = "done"
        store.save(run)
        return run
    try:
        memo = Memo.model_validate(document)
    except ValidationError:
        memo = None
    run.blocks = _blocks(result.violations, memo, ledger)
    run.outcome = "blocked"
    run.stage = "done"
    store.save(run)
    return run


def _memo_from_model(
    store: RunStore,
    run: RunRecord,
    ledger: Ledger,
    llm_transport: LlmTransport | None,
) -> Memo:
    rows = excerpt_rows(ledger, run.id, load_catalog())
    if not rows:
        raise LlmError("receipts did not include the catalog fields")
    user = canonical_json(
        {
            "report_id": run.id,
            "run_id": run.id,
            "created_at": run.recorded_at,
            "input": {"kind": run.kind, "raw": run.query},
            "subject": None
            if run.subject_id is None
            else {"type": "solana_mint", "id": run.subject_id},
            "excerpts": rows,
            "instructions": SYSTEM_PROMPT,
        }
    ).decode("utf-8")
    text = complete(load_llm_settings(), user, transport=llm_transport)
    memo = parse_memo(text)
    if memo.report_id != run.id or memo.run_id != run.id:
        raise LlmError("the model memo does not match this run")
    store.save(run)
    return memo


def _finish_search(
    store: RunStore,
    run: RunRecord,
    status: str,
    candidates: list,
    label: str,
    recorded_at: str,
    body: dict[str, object],
) -> RunRecord:
    if status not in {"ambiguous", "unresolved"}:
        return _fail(store, run.id, "the search receipt could not be read")
    run.outcome = status  # type: ignore[assignment]
    run.candidates = candidates
    run.label = label
    run.recorded_at = recorded_at
    run.subject_id = None
    run.search_receipt_id = _save_search(store, run, label, recorded_at, body)
    run.stage = "done"
    if status == "ambiguous":
        run.message = "The search receipt names more than one coin. No coin was selected."
    else:
        run.message = "No Solana mint in that search receipt."
    store.save(run)
    return run


def _save_search(
    store: RunStore,
    run: RunRecord,
    label: str,
    recorded_at: str,
    body: dict[str, object],
) -> str:
    encoded = canonical_json(body)
    receipt_id = sha256_hex(encoded)
    store.write_canonical(
        run.id,
        "search-receipt.json",
        {
            "label": label,
            "recorded_at": recorded_at,
            "endpoint_key": "search",
            "http_status": 200,
            "url_path": "/search",
            "params": {"query": run.query},
            "receipt_id": receipt_id,
            "body": body,
        },
    )
    return receipt_id


def _as_replay(memo: Memo, report_id: str) -> Memo:
    payload = memo.model_dump(mode="json", by_alias=True)
    payload["report_id"] = report_id
    payload["model"] = {"name": "replay", "provider": "recorded"}
    return Memo.model_validate(payload)


def _save_memo(store: RunStore, run_id: str, memo: Memo) -> None:
    store.write_document(run_id, "memo.json", memo.model_dump(mode="json", by_alias=True))


def _save_raw_memo(store: RunStore, run_id: str, document: dict[str, object]) -> None:
    store.write_document(run_id, "memo.json", document)


def _blocks(violations: list, memo: Memo | None, ledger: Ledger) -> list[BlockItem]:
    claims = {} if memo is None else {claim.claim_id: claim for claim in memo.claims}
    items: list[BlockItem] = []
    for item in violations:
        claim = claims.get(item.claim_id) if item.claim_id else None
        metric = None if claim is None else claim.metric
        claim_value = None if claim is None else claim.value
        receipt_id = None
        field_path = None
        receipt_value = None
        if claim is not None and isinstance(claim.binding, ReceiptBinding):
            receipt_id = claim.binding.receipt_id
            field_path = claim.binding.field_path
            receipt_value = _receipt_string(ledger, receipt_id, field_path)
        items.append(
            BlockItem(
                rule=item.rule,
                claim_id=item.claim_id,
                detail=item.detail,
                metric=metric,
                claim_value=claim_value,
                receipt_id=receipt_id,
                field_path=field_path,
                receipt_value=receipt_value,
            )
        )
    return items


def _receipt_string(ledger: Ledger, receipt_id: str, field_path: str) -> str | None:
    try:
        receipt = ledger.get(receipt_id)
        parsed = loads(ledger.get_body(receipt.response_sha256))
        node = resolve_pointer(parsed, field_path)
    except (KeyError, LedgerError, PointerError, CanonicalError):
        return None
    if isinstance(node, str):
        return node
    return None


def _bundle(memo: Memo, ledger: Ledger) -> dict[str, object]:
    receipts = ledger.list_run(memo.run_id)
    return bundle_document(
        memo,
        receipts,
        catalog_bytes=file_bytes(_ROOT / "data" / "field_catalog.yaml"),
        tolerances_bytes=file_bytes(_ROOT / "data" / "tolerances.yaml"),
        git_commit=_git_commit(),
    )


def _git_commit() -> str:
    try:
        output = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=_ROOT,
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    text = output.strip()
    if len(text) != 40 or any(char not in "0123456789abcdef" for char in text):
        return "unknown"
    return text


def _require_model() -> None:
    try:
        load_llm_settings()
    except LlmError as exc:
        raise RunError(str(exc)) from None


def _require_coingecko() -> Settings:
    try:
        return load_settings()
    except ConfigError as exc:
        raise RunError(str(exc)) from None


def _fail(store: RunStore, run_id: str, message: str) -> RunRecord:
    run = store.load(run_id)
    if run.stage == "done":
        return run
    run.outcome = "error"
    run.message = message
    if run.stage != "done":
        run.stopped = run.stage
    run.stage = "done"
    store.save(run)
    return run


def _stamp(now: datetime) -> str:
    if now.tzinfo is None:
        raise RunError("now must be timezone-aware")
    return now.astimezone(UTC).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_stamp(value: str) -> datetime:
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        raise RunError("receipt time is missing")
    return parsed

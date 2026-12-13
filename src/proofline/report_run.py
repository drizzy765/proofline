"""Run one due-diligence memo and write its bundle.

Replay uses the recorded mint files and does not load the CoinGecko key.
Live fetch prefers the CoinGecko MCP transport and falls back to REST.
``--anchor`` is the only path that sends a Solana transaction.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from proofline.agent.results import Ambiguous, Blocked, Unresolved, new_id
from proofline.agent.search import classify_search
from proofline.bundle import attach_anchor, bundle_document, file_bytes
from proofline.canonical import loads
from proofline.claims.assemble import AssembleError, assemble_recorded_memo, memo_from_stored
from proofline.claims.models import Candidate, Memo
from proofline.claims.render import display
from proofline.coingecko.catalog import load_catalog
from proofline.coingecko.client import HttpxTransport, Transport, call
from proofline.coingecko.mcp_client import PreferMcpThenRest
from proofline.coingecko.record import mint_calls
from proofline.config import Settings, load_settings
from proofline.firewall.engine import check
from proofline.ledger.models import Receipt, Subject
from proofline.ledger.store import Ledger
from proofline.paths import BUNDLES_DIR, PROTECTED_BUNDLE, RECORDED_DIR, ROOT
from proofline.refresh import (
    attach_freshness,
    freshness_record,
    iso_now,
    load_bundle,
    mint_from_bundle,
    source_bytes_unchanged,
    verify_source_hash,
)
from proofline.solana.anchor import MAINNET_RPC, Cluster, SentAnchor, anchor, wait_for_memo
from proofline.solana.keys import KeyLoadError, load_keypair
from proofline.solana.rpc import HttpxRpc
from proofline.verifier.tolerances import load_tolerances

_CATALOG = ROOT / "data" / "field_catalog.yaml"
_TOLERANCES = ROOT / "data" / "tolerances.yaml"
_BASE58 = set("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")


class ReportError(Exception):
    """The report cannot be written. The message has no secret and no claim value."""


def classify_query(raw: str) -> Literal["solana_mint", "ticker"]:
    """Treat a base58 mint as a mint. Everything else is a ticker."""
    text = raw.strip()
    if 32 <= len(text) <= 44 and all(char in _BASE58 for char in text):
        return "solana_mint"
    return "ticker"


@dataclass(frozen=True)
class ReportOutcome:
    """A written memo bundle, a firewall block, or a ticker stop."""

    kind: Literal["memo", "blocked", "ambiguous", "unresolved"]
    path: Path | None
    report_id: str
    memo: Memo | None
    blocked: Blocked | None
    candidates: list[Candidate] | None = None


def run_report(
    raw: str,
    *,
    kind: Literal["solana_mint", "ticker"],
    replay: bool,
    out: Path | None,
    do_anchor: bool,
    cluster: Cluster = "mainnet-beta",
    transport: Transport | None = None,
    settings: Settings | None = None,
    now: datetime | None = None,
    bundles_dir: Path | None = None,
) -> ReportOutcome:
    """Collect evidence, assemble the fixed memo, and write the bundle."""
    dest = bundles_dir if bundles_dir is not None else BUNDLES_DIR
    if replay and do_anchor:
        raise ReportError("replay does not send a Solana transaction")
    if kind == "ticker":
        if replay:
            raise ReportError("ticker report is not a replay of recorded mint files")
        return _live_ticker(
            raw,
            out=out,
            transport=transport,
            settings=settings,
            now=now,
        )
    mint = raw.strip()
    if mint == "":
        raise ReportError("mint is empty")
    report_id = new_id()
    run_id = report_id
    catalog = load_catalog()
    tolerances = load_tolerances()
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Ledger(Path(tmp) / "report.sqlite")
        if replay:
            assembled = assemble_recorded_memo(
                RECORDED_DIR,
                ledger,
                catalog,
                mint=mint,
                run_id=run_id,
                report_id=report_id,
            )
            memo = assembled.memo
            clock = datetime.fromisoformat(assembled.recorded_at.replace("Z", "+00:00"))  # noqa: FURB162
        else:
            memo, clock = _live_memo(
                mint,
                ledger=ledger,
                catalog=catalog,
                run_id=run_id,
                report_id=report_id,
                transport=transport,
                settings=settings,
                now=now,
            )
        rendered = display(memo)
        result = check(memo, ledger, catalog, tolerances, clock, rendered=rendered)
        if not result.ok:
            first = result.violations[0]
            blocked = Blocked(
                rule=first.rule,
                claim_id=first.claim_id,
                detail=first.detail,
                claim_value=_claim_value(memo, first.claim_id),
                receipt_value=first.detail,
            )
            path = _write_blocked(blocked, report_id=report_id, out=out, dest=dest)
            return ReportOutcome(
                kind="blocked",
                path=path,
                report_id=report_id,
                memo=None,
                blocked=blocked,
            )
        receipts = ledger.list_run(run_id)
        document = bundle_document(
            memo,
            receipts,
            catalog_bytes=file_bytes(_CATALOG),
            tolerances_bytes=file_bytes(_TOLERANCES),
            git_commit=_git_commit(),
        )
        if do_anchor:
            document = _anchor_document(document, cluster=cluster)
        path = _write_bundle(document, report_id=report_id, out=out, dest=dest)
        return ReportOutcome(
            kind="memo",
            path=path,
            report_id=report_id,
            memo=memo,
            blocked=None,
        )


def _live_ticker(
    raw: str,
    *,
    out: Path | None,
    transport: Transport | None,
    settings: Settings | None,
    now: datetime | None,
) -> ReportOutcome:
    _ = out
    ticker = raw.strip()
    if ticker == "":
        raise ReportError("ticker is empty")
    report_id = new_id()
    loaded = settings if settings is not None else load_settings()
    caller: Transport = transport if transport is not None else PreferMcpThenRest(HttpxTransport())
    clock = now if now is not None else datetime.now(UTC)
    subject = Subject(type="coingecko_id", id="search")
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Ledger(Path(tmp) / "report.sqlite")
        receipt = call(
            "search",
            path_params={},
            query={"query": ticker},
            subject=subject,
            run_id=report_id,
            ledger=ledger,
            settings=loaded,
            now=clock,
            transport=caller,
        )
        if receipt.error is not None or receipt.http_status is None:
            raise ReportError("CoinGecko call failed")
        if receipt.http_status < 200 or receipt.http_status >= 300:
            raise ReportError("CoinGecko call failed")
        parsed = loads(ledger.get_body(receipt.response_sha256))
        classified = classify_search(parsed)
        if isinstance(classified, Ambiguous):
            return ReportOutcome(
                kind="ambiguous",
                path=None,
                report_id=report_id,
                memo=None,
                blocked=None,
                candidates=list(classified.candidates),
            )
        if isinstance(classified, Unresolved):
            return ReportOutcome(
                kind="unresolved",
                path=None,
                report_id=report_id,
                memo=None,
                blocked=None,
            )
        raise ReportError("ticker did not resolve to a Solana mint")


def _live_memo(
    mint: str,
    *,
    ledger: Ledger,
    catalog,
    run_id: str,
    report_id: str,
    transport: Transport | None = None,
    settings: Settings | None = None,
    now: datetime | None = None,
) -> tuple[Memo, datetime]:
    loaded = settings if settings is not None else load_settings()
    caller: Transport = transport if transport is not None else PreferMcpThenRest(HttpxTransport())
    subject = Subject(type="solana_mint", id=mint)
    clock = now if now is not None else datetime.now(UTC)
    stored: dict[str, tuple[Receipt, dict[str, object]]] = {}
    for endpoint_key, path_params, query in mint_calls(mint):
        receipt = call(
            endpoint_key,
            path_params=path_params,
            query=query,
            subject=subject,
            run_id=run_id,
            ledger=ledger,
            settings=loaded,
            now=clock,
            transport=caller,
        )
        if receipt.error is not None or receipt.http_status is None:
            raise ReportError("CoinGecko call failed")
        if receipt.http_status < 200 or receipt.http_status >= 300:
            raise ReportError("CoinGecko call failed")
        body_text = ledger.get_body(receipt.response_sha256)
        parsed = loads(body_text)
        if not isinstance(parsed, dict):
            raise ReportError("CoinGecko body is not an object")
        stored[endpoint_key] = (receipt, parsed)
    stamp = clock.strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        memo = memo_from_stored(
            stored,
            catalog,
            mint=mint,
            run_id=run_id,
            recorded_at=stamp,
            report_id=report_id,
            model="assemble",
            provider="proofline",
        )
    except AssembleError as exc:
        raise ReportError("memo could not be assembled") from exc
    return memo, clock


def _anchor_document(document: dict[str, object], *, cluster: Cluster) -> dict[str, object]:
    key_path = os.environ.get("ANCHOR_KEYPAIR_PATH", "").strip()
    if key_path == "":
        raise ReportError("ANCHOR_KEYPAIR_PATH is empty")
    try:
        keypair = load_keypair(Path(key_path))
    except KeyLoadError as exc:
        raise ReportError("anchor keypair cannot be loaded") from exc
    bundle_hash = document["bundle_hash"]
    if not isinstance(bundle_hash, str):
        raise ReportError("bundle hash is missing")
    url = MAINNET_RPC if cluster == "mainnet-beta" else "https://api.devnet.solana.com"
    rpc = HttpxRpc(url)
    try:
        sent: SentAnchor = anchor(
            bundle_hash,
            firewall_ok=True,
            keypair=keypair,
            rpc=rpc,
            cluster=cluster,
        )
        fetched = wait_for_memo(sent.signature, rpc)
    finally:
        rpc.close()
    return attach_anchor(
        document,
        {
            "cluster": cluster,
            "signature": sent.signature,
            "slot": fetched.slot,
            "block_time": fetched.block_time,
            "signer": sent.signer,
        },
    )


def _write_bundle(
    document: dict[str, object],
    *,
    report_id: str,
    out: Path | None,
    dest: Path,
) -> Path:
    path = out if out is not None else dest / f"{report_id}.json"
    if path.name == PROTECTED_BUNDLE:
        raise ReportError("refusing to overwrite the judge bundle")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    return path


def _write_blocked(blocked: Blocked, *, report_id: str, out: Path | None, dest: Path) -> Path:
    path = out if out is not None else dest / f"{report_id}.blocked.json"
    if path.name == PROTECTED_BUNDLE:
        raise ReportError("refusing to overwrite the judge bundle")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = blocked.model_dump(mode="json")
    payload["report_id"] = report_id
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def run_refresh(
    source_path: Path,
    *,
    out: Path | None,
    do_anchor: bool,
    cluster: Cluster = "mainnet-beta",
    transport: Transport | None = None,
    settings: Settings | None = None,
    now: datetime | None = None,
    bundles_dir: Path | None = None,
) -> ReportOutcome:
    """Refetch the five receipts into a new bundle. The source file is not written."""
    dest = bundles_dir if bundles_dir is not None else BUNDLES_DIR
    before = source_path.read_bytes()
    try:
        source = load_bundle(source_path)
        verify_source_hash(source)
        mint = mint_from_bundle(source)
    except ValueError as exc:
        raise ReportError(str(exc)) from exc
    report_id = new_id()
    run_id = report_id
    catalog = load_catalog()
    tolerances = load_tolerances()
    clock = now if now is not None else datetime.now(UTC)
    stamp = iso_now(clock)
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Ledger(Path(tmp) / "refresh.sqlite")
        try:
            memo, clock = _live_memo(
                mint,
                ledger=ledger,
                catalog=catalog,
                run_id=run_id,
                report_id=report_id,
                transport=transport,
                settings=settings,
                now=clock,
            )
        except ReportError:
            source_bytes_unchanged(source_path, before)
            raise ReportError("CoinGecko call failed") from None
        rendered = display(memo)
        result = check(memo, ledger, catalog, tolerances, clock, rendered=rendered)
        if not result.ok:
            first = result.violations[0]
            blocked = Blocked(
                rule=first.rule,
                claim_id=first.claim_id,
                detail=first.detail,
                claim_value=_claim_value(memo, first.claim_id),
                receipt_value=first.detail,
            )
            source_bytes_unchanged(source_path, before)
            path = _write_blocked(blocked, report_id=report_id, out=out, dest=dest)
            return ReportOutcome(
                kind="blocked",
                path=path,
                report_id=report_id,
                memo=None,
                blocked=blocked,
            )
        receipts = ledger.list_run(run_id)
        document = bundle_document(
            memo,
            receipts,
            catalog_bytes=file_bytes(_CATALOG),
            tolerances_bytes=file_bytes(_TOLERANCES),
            git_commit=_git_commit(),
        )
        record = freshness_record(source, memo, refreshed_at=stamp)
        document = attach_freshness(document, record)
        if do_anchor:
            document = _anchor_document(document, cluster=cluster)
        source_bytes_unchanged(source_path, before)
        path = _write_bundle(document, report_id=report_id, out=out, dest=dest)
        source_bytes_unchanged(source_path, before)
        return ReportOutcome(
            kind="memo",
            path=path,
            report_id=report_id,
            memo=memo,
            blocked=None,
        )


def _claim_value(memo: Memo, claim_id: str | None) -> str | None:
    if claim_id is None:
        return None
    matches = [claim.value for claim in memo.claims if claim.claim_id == claim_id]
    if len(matches) != 1:
        return None
    return matches[0]


def _git_commit() -> str:
    try:
        text = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return text.strip() or "unknown"

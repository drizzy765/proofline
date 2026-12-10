"""Fixed-memo runner.

A mint is collected with ``mint_calls`` and drafted by the injected model.
The runner sets the memo's identity fields, renders the display string, and
runs the firewall. A blocked draft is sent back up to ``MAX_ATTEMPTS`` times.
A ticker uses one search receipt. The search schema has no Solana mint, so
the result is ``ambiguous`` or ``unresolved`` and the model is not called.

The ticker search receipt uses subject ``{type: coingecko_id, id: search}``.
A ticker is not a legal subject, and the memo subject stays null. This module
does not open a socket. The caller supplies the transport and the drafter.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Literal

from pydantic import ValidationError
from solders.pubkey import Pubkey

from proofline.agent.llm import LlmError
from proofline.agent.prompts import EvidenceItem, draft_messages, retry_message
from proofline.agent.results import Ambiguous, Blocked, Unresolved, new_id
from proofline.agent.search import classify_search
from proofline.canonical import CanonicalError, loads
from proofline.claims.models import Memo
from proofline.claims.render import RenderError, display
from proofline.coingecko.catalog import Catalog
from proofline.coingecko.client import Transport, call
from proofline.coingecko.record import mint_calls
from proofline.config import Settings
from proofline.firewall.engine import check
from proofline.firewall.rules import Violation
from proofline.ledger.models import Subject
from proofline.ledger.store import Ledger
from proofline.verifier.tolerances import MetricTolerance

MAX_ATTEMPTS = 3
_DRAFT_KEYS = ("lines", "claims", "entities", "unavailable")
_TICKER_SEARCH_SUBJECT = Subject(type="coingecko_id", id="search")
_LOG = logging.getLogger("proofline.agent.runner")

Drafter = Callable[[list[dict[str, str]]], str]


class RunInputError(Exception):
    """The mint or ticker cannot be sent. The message does not contain a key."""


def run_memo(
    raw: str,
    *,
    kind: Literal["solana_mint", "ticker"],
    model: str,
    provider: str,
    run_id: str,
    ledger: Ledger,
    settings: Settings,
    now: datetime,
    transport: Transport,
    drafter: Drafter,
    catalog: Catalog,
    tolerances: dict[str, MetricTolerance],
    id_factory: Callable[[], str] | None = None,
) -> Memo | Blocked | Ambiguous | Unresolved:
    """Run one fixed memo. ``drafter`` and ``transport`` are required.

    Raises ``RunInputError`` for an empty input or a mint that is not a
    Solana address. Those cases do not call ``transport`` or ``drafter``.
    """
    if raw.strip() == "":
        raise RunInputError("input is empty")
    if kind == "ticker":
        return _ticker(
            raw, run_id=run_id, ledger=ledger, settings=settings, now=now, transport=transport
        )
    _require_mint(raw)
    return _mint(
        raw,
        model=model,
        provider=provider,
        run_id=run_id,
        ledger=ledger,
        settings=settings,
        now=now,
        transport=transport,
        drafter=drafter,
        catalog=catalog,
        tolerances=tolerances,
        report_id=(new_id if id_factory is None else id_factory)(),
    )


def _ticker(
    raw: str,
    *,
    run_id: str,
    ledger: Ledger,
    settings: Settings,
    now: datetime,
    transport: Transport,
) -> Ambiguous | Unresolved:
    receipt = call(
        "search",
        path_params={},
        query={"query": raw},
        subject=_TICKER_SEARCH_SUBJECT,
        run_id=run_id,
        ledger=ledger,
        settings=settings,
        now=now,
        transport=transport,
        sleeper=_refuse_sleep,
    )
    if receipt.error is not None or receipt.http_status is None:
        return Unresolved()
    if receipt.http_status < 200 or receipt.http_status >= 300:
        return Unresolved()
    body = loads(ledger.get_body(receipt.response_sha256))
    return classify_search(body)


def _mint(
    raw: str,
    *,
    model: str,
    provider: str,
    run_id: str,
    ledger: Ledger,
    settings: Settings,
    now: datetime,
    transport: Transport,
    drafter: Drafter,
    catalog: Catalog,
    tolerances: dict[str, MetricTolerance],
    report_id: str,
) -> Memo | Blocked:
    subject = Subject(type="solana_mint", id=raw)
    receipts = []
    for endpoint_key, path_params, query in mint_calls(raw):
        receipts.append(
            call(
                endpoint_key,
                path_params=path_params,
                query=query,
                subject=subject,
                run_id=run_id,
                ledger=ledger,
                settings=settings,
                now=now,
                transport=transport,
                sleeper=_refuse_sleep,
            )
        )
    secret = settings.coingecko_api_key_value()
    evidence = [
        EvidenceItem(
            receipt_id=receipt.receipt_id,
            endpoint_key=receipt.endpoint_key,
            body_json=ledger.get_body(receipt.response_sha256),
        )
        for receipt in receipts
    ]
    messages = draft_messages(evidence, secret=secret)
    created_at = _stamp(now)
    last = ("FW-14", None, "schema")
    for attempt in range(1, MAX_ATTEMPTS + 1):
        memo, notes, done = _one_attempt(
            messages,
            drafter,
            raw=raw,
            model=model,
            provider=provider,
            run_id=run_id,
            report_id=report_id,
            created_at=created_at,
            ledger=ledger,
            catalog=catalog,
            tolerances=tolerances,
            now=now,
        )
        if done and memo is not None:
            return memo
        if not notes:
            notes = [Violation(rule="FW-99", claim_id=None, detail="firewall failed")]
        for note in notes:
            _LOG.info("attempt=%s rule=%s claim_id=%s", attempt, note.rule, note.claim_id or "")
        last = (notes[0].rule, notes[0].claim_id, notes[0].detail)
        messages.append({"role": "user", "content": retry_message(notes, secret=secret)})
    return Blocked(rule=last[0], claim_id=last[1], detail=last[2])


def _one_attempt(
    messages: list[dict[str, str]],
    drafter: Drafter,
    *,
    raw: str,
    model: str,
    provider: str,
    run_id: str,
    report_id: str,
    created_at: str,
    ledger: Ledger,
    catalog: Catalog,
    tolerances: dict[str, MetricTolerance],
    now: datetime,
) -> tuple[Memo | None, list[Violation], bool]:
    try:
        text = drafter(messages)
    except LlmError:
        return None, [Violation(rule="FW-14", claim_id=None, detail="schema")], False
    draft = _draft_object(text)
    if draft is None:
        return None, [Violation(rule="FW-14", claim_id=None, detail="schema")], False
    try:
        memo = _overlay(
            draft,
            raw=raw,
            model=model,
            provider=provider,
            run_id=run_id,
            report_id=report_id,
            created_at=created_at,
        )
    except ValidationError:
        return None, [Violation(rule="FW-14", claim_id=None, detail="schema")], False
    try:
        rendered = display(memo)
    except RenderError:
        rendered = None
    result = check(memo, ledger, catalog, tolerances, now, rendered=rendered)
    if result.ok:
        return memo, [], True
    return None, list(result.violations), False


def _overlay(
    draft: dict[str, object],
    *,
    raw: str,
    model: str,
    provider: str,
    run_id: str,
    report_id: str,
    created_at: str,
) -> Memo:
    return Memo.model_validate(
        {
            "schema": "proofline.memo/v1",
            "report_id": report_id,
            "run_id": run_id,
            "created_at": created_at,
            "input": {"kind": "solana_mint", "raw": raw},
            "resolution": {"status": "mint_given", "search_receipt_id": None, "candidates": []},
            "subject": {"type": "solana_mint", "id": raw},
            "model": {"name": model, "provider": provider},
            "lines": draft["lines"],
            "claims": draft["claims"],
            "entities": draft["entities"],
            "unavailable": draft["unavailable"],
        }
    )


def _draft_object(text: str) -> dict[str, object] | None:
    try:
        parsed = loads(text)
    except CanonicalError:
        return None
    if not isinstance(parsed, dict):
        return None
    if any(key not in parsed for key in _DRAFT_KEYS):
        return None
    return parsed


def _require_mint(value: str) -> None:
    try:
        Pubkey.from_string(value)
    except Exception:  # noqa: BLE001 -- solders text is not a useful error
        raise RunInputError("mint is not a Solana address") from None


def _stamp(now: datetime) -> str:
    if now.tzinfo is None:
        raise RunInputError("now must be timezone-aware")
    return now.astimezone(UTC).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def _refuse_sleep(_delay: float) -> None:
    raise RunInputError("retry sleep is not used by the runner")

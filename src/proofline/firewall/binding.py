"""Receipt and calculator binding rules, FW-03 through FW-10 and FW-12.

A pool claim may use ``solana_pool`` while the pools receipt subject stays the
queried mint, when the row echo path equals the pool id. Other claims must
match the receipt subject. A ticker subject is rejected.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation

from proofline.canonical import CanonicalError, loads
from proofline.claims.calc import REGISTRY as CALC_REGISTRY
from proofline.claims.calc import CalcError, fdv, liquidity_to_mcap, top_n_share
from proofline.claims.models import CalcBinding, Claim, Entity, Memo, ReceiptBinding
from proofline.coingecko.catalog import (
    Catalog,
    CatalogEntry,
    PointerError,
    echo_path,
    find_entry,
    resolve_pointer,
)
from proofline.firewall.rules import Violation, violation
from proofline.ledger.models import ChainError, Receipt, Subject
from proofline.ledger.store import Ledger, LedgerError
from proofline.verifier.tolerances import MetricTolerance

_ALLOWED_SUBJECTS = {"coingecko_id", "solana_mint", "solana_pool"}
_SUPPLY_ROLES = {"total_supply", "max_supply"}


def check_subject_type(subject_type: str, claim_id: str | None = None) -> list[Violation]:
    """FW-08 for a subject type that is not a mint, pool, or coin id."""
    if subject_type in _ALLOWED_SUBJECTS:
        return []
    detail = "ticker is not a subject" if subject_type == "ticker" else "unknown subject"
    return [violation("FW-08", claim_id, detail)]


def bind_memo(
    memo: Memo,
    ledger: Ledger,
    catalog: Catalog,
    tolerances: dict[str, MetricTolerance],
    now: datetime,
) -> list[Violation]:
    """Check every claim and entity. Calc inputs are checked before the calc."""
    violations: list[Violation] = []
    for claim in memo.claims:
        violations.extend(
            check_claim(memo, claim, ledger, catalog, tolerances, now, set())
        )
    for entity in memo.entities:
        violations.extend(check_entity(memo, entity, ledger, catalog, tolerances, now))
    return violations


def check_claim(
    memo: Memo,
    claim: Claim,
    ledger: Ledger,
    catalog: Catalog,
    tolerances: dict[str, MetricTolerance],
    now: datetime,
    stack: set[str],
) -> list[Violation]:
    """FW-03..FW-10 and FW-12 for one claim."""
    if isinstance(claim.binding, CalcBinding):
        return check_calc(memo, claim, ledger, catalog, tolerances, now, stack)
    return check_receipt_claim(memo, claim, ledger, catalog, tolerances, now)


def check_receipt_claim(
    memo: Memo,
    claim: Claim,
    ledger: Ledger,
    catalog: Catalog,
    tolerances: dict[str, MetricTolerance],
    now: datetime,
) -> list[Violation]:
    """Bind one field claim to its receipt."""
    if not isinstance(claim.binding, ReceiptBinding):
        return [violation("FW-10", claim.claim_id, "field claim has no receipt binding")]
    loaded = _load_receipt(memo, claim.binding.receipt_id, claim.claim_id, ledger)
    if isinstance(loaded, Violation):
        return [loaded]
    receipt, body = loaded
    if _failed(receipt):
        return [violation("FW-12", claim.claim_id, "receipt failed")]
    try:
        node = resolve_pointer(body, claim.binding.field_path)
    except PointerError:
        return [violation("FW-04", claim.claim_id, "path does not resolve")]
    if node is None:
        return [
            violation("FW-04", claim.claim_id, "path is null"),
            violation("FW-11", claim.claim_id, "null source field"),
        ]
    entry = find_entry(catalog, receipt.endpoint_key, claim.binding.field_path)
    if entry is None:
        return [violation("FW-06", claim.claim_id, "path is not in the catalog")]
    violations: list[Violation] = []
    if entry.metric != claim.metric:
        violations.append(violation("FW-06", claim.claim_id, "metric does not match the catalog"))
    if entry.unit != claim.unit:
        violations.append(violation("FW-07", claim.claim_id, "unit does not match the catalog"))
    violations.extend(_subject_checks(claim.claim_id, claim.subject, receipt, entry, body, claim.binding.field_path))
    violations.extend(_time_checks(claim.claim_id, claim.as_of, claim.metric, receipt, entry, body, tolerances, now))
    try:
        expected = _convert(_decimal_node(node, entry), entry.conversion)
    except (InvalidOperation, ValueError):
        violations.append(violation("FW-04", claim.claim_id, "node is not numeric"))
        return violations
    if Decimal(claim.value) != expected:
        violations.append(violation("FW-05", claim.claim_id, "value does not match the receipt"))
    return violations


def check_entity(
    memo: Memo,
    entity: Entity,
    ledger: Ledger,
    catalog: Catalog,
    tolerances: dict[str, MetricTolerance],
    now: datetime,
) -> list[Violation]:
    """Bind one entity. The label must be the catalog label for the stored value."""
    loaded = _load_receipt(memo, entity.binding.receipt_id, None, ledger)
    if isinstance(loaded, Violation):
        return [loaded]
    receipt, body = loaded
    if _failed(receipt):
        return [violation("FW-12", None, "receipt failed")]
    try:
        node = resolve_pointer(body, entity.binding.field_path)
    except PointerError:
        return [violation("FW-04", None, "path does not resolve")]
    entry = find_entry(catalog, receipt.endpoint_key, entity.binding.field_path)
    if entry is None:
        return [violation("FW-06", None, "path is not in the catalog")]
    violations = _subject_checks(None, entity.subject, receipt, entry, body, entity.binding.field_path)
    label = entry.labels.get(node) if isinstance(node, str) else None
    if label != entity.name:
        violations.append(violation("FW-05", None, "entity label does not match the receipt"))
    age_anchor = receipt.fetched_at
    violations.extend(
        _age_only(None, age_anchor, "security_flags", receipt, tolerances, now)
    )
    return violations


def check_calc(
    memo: Memo,
    claim: Claim,
    ledger: Ledger,
    catalog: Catalog,
    tolerances: dict[str, MetricTolerance],
    now: datetime,
    stack: set[str],
) -> list[Violation]:
    """FW-10. Inputs must already pass, and the recomputed value must match."""
    binding = claim.binding
    if not isinstance(binding, CalcBinding):
        return [violation("FW-10", claim.claim_id, "calc claim has no calc binding")]
    if claim.claim_id in stack:
        return [violation("FW-10", claim.claim_id, "calc cycle")]
    if binding.fn not in CALC_REGISTRY or binding.fn_version != "v1":
        return [violation("FW-10", claim.claim_id, "calculator is not whitelisted")]
    if binding.fn == "liquidity_to_mcap" and _line_uses(memo, claim.claim_id):
        return [violation("FW-10", claim.claim_id, "liquidity_to_mcap is not a memo line")]
    if binding.fn == "fdv" and _fdv_field_exists(memo, claim.subject):
        return [violation("FW-10", claim.claim_id, "fdv field is already bound")]
    by_id = {item.claim_id: item for item in memo.claims}
    inputs: list[Claim] = []
    for claim_id in binding.inputs:
        item = by_id.get(claim_id)
        if item is None:
            return [violation("FW-10", claim.claim_id, "calc input is missing")]
        inputs.append(item)
    nested: list[Violation] = []
    for item in inputs:
        nested.extend(check_claim(memo, item, ledger, catalog, tolerances, now, stack | {claim.claim_id}))
    if nested:
        return [violation("FW-10", claim.claim_id, "calc input failed"), *nested]
    role_error = _role_error(binding, inputs, claim)
    if role_error is not None:
        return [role_error]
    try:
        expected = _apply(binding, inputs)
    except CalcError:
        return [violation("FW-10", claim.claim_id, "calculator rejected the inputs")]
    if expected != Decimal(claim.value):
        return [violation("FW-10", claim.claim_id, "calc value does not match")]
    return []


def _load_receipt(
    memo: Memo,
    receipt_id: str,
    claim_id: str | None,
    ledger: Ledger,
) -> tuple[Receipt, object] | Violation:
    try:
        receipt = ledger.get(receipt_id)
    except (KeyError, ChainError):
        return violation("FW-03", claim_id, "receipt is missing")
    if receipt.run_id != memo.run_id:
        return violation("FW-03", claim_id, "receipt is from another run")
    report = ledger.verify_chain(memo.run_id)
    if not report.ok and report.failing_seq is not None and report.failing_seq <= receipt.seq:
        return violation("FW-03", claim_id, report.detail)
    try:
        body = loads(ledger.get_body(receipt.response_sha256))
    except (LedgerError, CanonicalError):
        return violation("FW-04", claim_id, "body is missing")
    return receipt, body


def _failed(receipt: Receipt) -> bool:
    if receipt.error is not None:
        return True
    return receipt.http_status is None or receipt.http_status < 200 or receipt.http_status >= 300


def _subject_checks(
    claim_id: str | None,
    subject: Subject,
    receipt: Receipt,
    entry: CatalogEntry,
    body: object,
    concrete_path: str,
) -> list[Violation]:
    violations = check_subject_type(subject.type, claim_id)
    if entry.subject_type == "solana_pool":
        echoed = _echo(entry, concrete_path, body)
        if echoed is None or subject.type != "solana_pool" or subject.id != echoed:
            violations.append(violation("FW-08", claim_id, "pool subject does not match the row"))
        return violations
    if subject != receipt.subject:
        violations.append(violation("FW-08", claim_id, "subject does not match the receipt"))
    if entry.subject_echo_path is not None:
        try:
            echoed = resolve_pointer(body, entry.subject_echo_path)
        except PointerError:
            violations.append(violation("FW-08", claim_id, "subject echo does not resolve"))
        else:
            if echoed != subject.id:
                violations.append(violation("FW-08", claim_id, "subject echo does not match"))
    return violations


def _echo(entry: CatalogEntry, concrete_path: str, body: object) -> object | None:
    path = echo_path(entry, concrete_path)
    if path is None:
        return None
    try:
        return resolve_pointer(body, path)
    except PointerError:
        return None


def _time_checks(
    claim_id: str | None,
    as_of_text: str,
    metric: str,
    receipt: Receipt,
    entry: CatalogEntry,
    body: object,
    tolerances: dict[str, MetricTolerance],
    now: datetime,
) -> list[Violation]:
    violations: list[Violation] = []
    try:
        as_of = _parse_time(as_of_text)
        fetched = _parse_time(receipt.fetched_at)
    except ValueError:
        return [violation("FW-09", claim_id, "timestamp is not RFC3339")]
    if as_of > fetched:
        violations.append(violation("FW-09", claim_id, "as_of is after fetched_at"))
    if entry.provider_timestamp_path is not None:
        try:
            provider = resolve_pointer(body, entry.provider_timestamp_path)
        except PointerError:
            violations.append(violation("FW-09", claim_id, "provider timestamp is missing"))
        else:
            if not isinstance(provider, str) or provider != as_of_text:
                violations.append(violation("FW-09", claim_id, "as_of does not match the provider timestamp"))
    elif entry.live and as_of_text != receipt.fetched_at:
        violations.append(violation("FW-09", claim_id, "as_of does not match fetched_at"))
    violations.extend(_age_only(claim_id, as_of_text, metric, receipt, tolerances, now))
    return violations


def _age_only(
    claim_id: str | None,
    as_of_text: str,
    metric: str,
    receipt: Receipt,
    tolerances: dict[str, MetricTolerance],
    now: datetime,
) -> list[Violation]:
    row = tolerances.get(metric)
    if row is None:
        return [violation("FW-09", claim_id, "metric has no max age")]
    try:
        as_of = _parse_time(as_of_text)
    except ValueError:
        return [violation("FW-09", claim_id, "timestamp is not RFC3339")]
    if now.tzinfo is None:
        return [violation("FW-09", claim_id, "now is naive")]
    age = int((now.astimezone(UTC) - as_of).total_seconds())
    if age < 0 or age > row.max_age_s:
        return [violation("FW-09", claim_id, "receipt is stale")]
    return []


def _decimal_node(node: object, entry: CatalogEntry) -> Decimal:
    if entry.value_type == "numeric_string":
        if not isinstance(node, str):
            raise ValueError
        return Decimal(node)
    if entry.value_type == "number" and not isinstance(node, bool) and isinstance(node, (int, Decimal)):
        return Decimal(node)
    raise ValueError


def _convert(value: Decimal, conversion: str) -> Decimal:
    if conversion == "identity":
        return value
    if conversion == "ratio_to_percent":
        return value * Decimal(100)
    raise ValueError


def _line_uses(memo: Memo, claim_id: str) -> bool:
    return any(line.claim_id == claim_id for line in memo.lines)


def _fdv_field_exists(memo: Memo, subject: Subject) -> bool:
    return any(
        item.metric == "fdv_usd" and item.subject == subject and isinstance(item.binding, ReceiptBinding)
        for item in memo.claims
    )


def _role_error(binding: CalcBinding, inputs: list[Claim], claim: Claim) -> Violation | None:
    pairs = list(zip(binding.roles, inputs, strict=True))
    if binding.fn == "top_n_share":
        if binding.n != len(inputs) or binding.n is None or binding.n < 1:
            return violation("FW-10", claim.claim_id, "top_n_share length does not match")
        for role, item in pairs:
            if role != "share" or item.metric != "holder_share_pct" or item.unit != "percent":
                return violation("FW-10", claim.claim_id, "top_n_share input does not match")
            if item.subject != claim.subject:
                return violation("FW-10", claim.claim_id, "top_n_share subject does not match")
        if claim.metric != "top_n_share_pct" or claim.unit != "percent":
            return violation("FW-10", claim.claim_id, "top_n_share output does not match")
        return None
    roles = {role: item for role, item in pairs}
    if binding.fn == "fdv":
        return _fdv_roles(roles, claim)
    if binding.fn == "liquidity_to_mcap":
        return _ratio_roles(roles, claim)
    return violation("FW-10", claim.claim_id, "calculator is not whitelisted")


def _fdv_roles(roles: dict[str, Claim], claim: Claim) -> Violation | None:
    price = roles.get("price")
    supply = roles.get("max_supply", roles.get("total_supply"))
    if price is None or supply is None or set(roles) - {"price", *_SUPPLY_ROLES}:
        return violation("FW-10", claim.claim_id, "fdv inputs do not match")
    if price.metric != "price_usd" or price.unit != "usd" or price.subject != claim.subject:
        return violation("FW-10", claim.claim_id, "fdv price input does not match")
    if supply.metric != "supply" or supply.unit != "tokens" or supply.subject != claim.subject:
        return violation("FW-10", claim.claim_id, "fdv supply input does not match")
    if claim.metric != "fdv_usd" or claim.unit != "usd":
        return violation("FW-10", claim.claim_id, "fdv output does not match")
    return None


def _ratio_roles(roles: dict[str, Claim], claim: Claim) -> Violation | None:
    liquidity = roles.get("liquidity")
    mcap = roles.get("mcap")
    if liquidity is None or mcap is None or set(roles) != {"liquidity", "mcap"}:
        return violation("FW-10", claim.claim_id, "ratio inputs do not match")
    if liquidity.metric != "pool_liquidity_usd" or liquidity.unit != "usd":
        return violation("FW-10", claim.claim_id, "ratio liquidity input does not match")
    if mcap.metric != "market_cap_usd" or mcap.unit != "usd":
        return violation("FW-10", claim.claim_id, "ratio market cap input does not match")
    if claim.metric != "ratio" or claim.unit != "ratio":
        return violation("FW-10", claim.claim_id, "ratio output does not match")
    return None


def _apply(binding: CalcBinding, inputs: list[Claim]) -> Decimal:
    roles = {role: Decimal(item.value) for role, item in zip(binding.roles, inputs, strict=True)}
    if binding.fn == "top_n_share":
        return top_n_share([Decimal(item.value) for item in inputs])
    if binding.fn == "fdv":
        return fdv(roles)
    if binding.fn == "liquidity_to_mcap":
        return liquidity_to_mcap(roles)
    raise CalcError("unknown calculator")


def _parse_time(value: str) -> datetime:
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        raise ValueError("naive timestamp")
    return parsed.astimezone(UTC)

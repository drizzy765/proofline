"""Check a bundle file and, when it has an anchor, the memo on chain.

``VERIFIED`` is returned only when V1 through V5 pass on this call. V5 is a
finalized read-back. ``--refetch`` is accepted and does not call CoinGecko.
Freshness stays ``not_checked``. A public bundle has excerpts, not response
bodies, so V4 checks those excerpts, the catalog, and the calculators.
"""

from __future__ import annotations

import json
import time
from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from proofline.bundle import bundle_hash
from proofline.canonical import CanonicalError, canonical_json
from proofline.claims.calc import CalcError, get_calculator, top_n_share
from proofline.claims.models import CalcBinding, Claim, Memo, ReceiptBinding
from proofline.coingecko.catalog import Catalog, CatalogError, find_entry, load_catalog
from proofline.ledger.models import ChainError, Receipt, verify_receipts
from proofline.solana import messages
from proofline.solana.memo import MemoError, memo_text
from proofline.solana.readback import MemoNotFound, fetch_memo
from proofline.solana.readback_cache import CachedRead, recall, recall_fresh, remember
from proofline.solana.rpc import Rpc, RpcError
from proofline.verifier.anchor_status import classify_readback

Status = Literal["VERIFIED", "UNANCHORED", "UNVERIFIED", "UNVERIFIED_STALE", "TAMPERED", "INVALID"]
StepState = Literal["ok", "fail", "skipped"]
_STEP_IDS = ("V1", "V2", "V3", "V4", "V5")
_HEX64 = set("0123456789abcdef")
EXIT_CODES: dict[str, int] = {
    "VERIFIED": 0,
    "TAMPERED": 1,
    "INVALID": 1,
    "UNANCHORED": 1,
    "UNVERIFIED": 2,
    "UNVERIFIED_STALE": 2,
}


class Step(BaseModel):
    """One verifier step."""

    model_config = ConfigDict(extra="forbid")

    id: str
    status: StepState
    detail: str


class Freshness(BaseModel):
    """Per-claim freshness. This phase does not refetch."""

    model_config = ConfigDict(extra="forbid")

    claim_id: str
    status: Literal["not_checked"]


class Readback(BaseModel):
    """Metadata from a successful on-chain memo read-back. ``endpoint`` is a
    short label that never embeds an RPC key. ``read_at`` is the UTC time of the
    read, and it is also what a stale result shows."""

    model_config = ConfigDict(extra="forbid")

    slot: int | None = None
    block_time: int | None = None
    block_time_text: str | None = None
    commitment: str = "finalized"
    endpoint: str | None = None
    signature: str | None = None
    read_at: str | None = None
    cached: bool = False
    age_seconds: int | None = None


class VerifyResult(BaseModel):
    """Status of one verify call. ``steps`` always lists V1 through V5."""

    model_config = ConfigDict(extra="forbid")

    status: Status
    steps: list[Step]
    freshness: list[Freshness]
    readback: Readback | None = None


def failure_message(result: VerifyResult) -> str | None:
    """The one human sentence for a failed read-back, or None when not a failure."""
    if result.status not in {"UNVERIFIED", "UNVERIFIED_STALE"}:
        return None
    v5 = next((step for step in result.steps if step.id == "V5"), None)
    return v5.detail if v5 is not None else None


def default_anchor_keys_path() -> Path:
    """Return the repo ``anchor-keys.json``, searching upward from this file."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "anchor-keys.json"
        if candidate.is_file():
            return candidate
    return here.parents[3] / "anchor-keys.json"


def load_anchor_keys(path: Path | None = None) -> set[str]:
    """Load the published signer list. An empty or broken file raises ``ValueError``."""
    key_path = default_anchor_keys_path() if path is None else path
    try:
        loaded = json.loads(key_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("anchor keys are missing") from exc
    keys = loaded.get("keys") if isinstance(loaded, dict) else None
    if not isinstance(keys, list) or not all(isinstance(item, str) and item for item in keys):
        raise ValueError("anchor keys are missing")
    if not keys:
        raise ValueError("anchor keys are missing")
    return set(keys)


def verify(
    bundle: Mapping[str, Any],
    rpc: Rpc | None = None,
    *,
    refetch: bool = False,
    offline: bool = False,
    allowed_signers: AbstractSet[str] | None = None,
    catalog: Catalog | None = None,
    cache_ttl_s: float | None = None,
) -> VerifyResult:
    """Return the status of ``bundle``. Refetch does not change the status.

    ``rpc`` is used only for V5. ``offline`` skips that call and cannot return
    ``VERIFIED``. Exceptions from a step become a failing status, not a raise.
    """
    _ = refetch
    steps: list[Step] = []
    document = dict(bundle) if isinstance(bundle, Mapping) else None
    if document is None:
        steps.append(Step(id="V1", status="fail", detail="bundle is not an object"))
        return _finish("INVALID", steps, None)

    memo, v1_detail = _schema(document)
    if memo is None:
        steps.append(Step(id="V1", status="fail", detail=v1_detail))
        return _finish("INVALID", steps, None)
    steps.append(Step(id="V1", status="ok", detail="ok"))

    v2_ok, v2_detail = _hash(document)
    if not v2_ok:
        steps.append(Step(id="V2", status="fail", detail=v2_detail))
        return _finish("TAMPERED", steps, memo)
    steps.append(Step(id="V2", status="ok", detail="ok"))

    v3_ok, v3_detail = _chain(document)
    if not v3_ok:
        steps.append(Step(id="V3", status="fail", detail=v3_detail))
        return _finish("TAMPERED", steps, memo)
    steps.append(Step(id="V3", status="ok", detail="ok"))

    try:
        used_catalog = load_catalog() if catalog is None else catalog
    except (OSError, ValueError, ValidationError, CatalogError):
        steps.append(Step(id="V4", status="fail", detail="catalog is unreadable"))
        return _finish("INVALID", steps, memo)
    v4_ok, v4_detail = _excerpts(document, memo, used_catalog)
    if not v4_ok:
        steps.append(Step(id="V4", status="fail", detail=v4_detail))
        return _finish("INVALID", steps, memo)
    steps.append(Step(id="V4", status="ok", detail="ok"))

    status, v5_state, v5_detail, readback = _anchor_step(
        document,
        rpc=rpc,
        offline=offline,
        allowed_signers=allowed_signers,
        cache_ttl_s=cache_ttl_s,
    )
    steps.append(Step(id="V5", status=v5_state, detail=v5_detail))
    return _finish(status, steps, memo, readback)


def _finish(
    status: Status, steps: list[Step], memo: Memo | None, readback: Readback | None = None
) -> VerifyResult:
    seen = {step.id for step in steps}
    for step_id in _STEP_IDS:
        if step_id not in seen:
            steps.append(Step(id=step_id, status="skipped", detail="not run"))
    freshness: list[Freshness] = []
    if memo is not None:
        freshness = [
            Freshness(claim_id=claim.claim_id, status="not_checked") for claim in memo.claims
        ]
    return VerifyResult(status=status, steps=steps, freshness=freshness, readback=readback)


def _schema(document: dict[str, Any]) -> tuple[Memo | None, str]:
    if document.get("schema") != "proofline.bundle/v1":
        return None, "schema is not proofline.bundle/v1"
    if not _hex64(document.get("bundle_hash")):
        return None, "bundle hash is missing"
    report = document.get("report")
    receipts = document.get("receipts")
    chain = document.get("chain")
    if not isinstance(report, dict) or report.get("schema") != "proofline.memo/v1":
        return None, "memo schema is missing"
    if not isinstance(receipts, list) or not receipts:
        return None, "receipts are missing"
    if not isinstance(chain, dict) or not _hex64(chain.get("head_hash")):
        return None, "chain is missing"
    if not _hex64(document.get("catalog_sha256")) or not _hex64(document.get("tolerances_sha256")):
        return None, "catalog hash is missing"
    software = document.get("software")
    if not isinstance(software, dict) or software.get("name") != "proofline":
        return None, "software is missing"
    try:
        memo = Memo.model_validate(report)
    except ValidationError:
        return None, "memo schema is invalid"
    return memo, "ok"


def _hash(document: dict[str, Any]) -> tuple[bool, str]:
    try:
        recomputed = bundle_hash(document)
    except CanonicalError:
        return False, "bundle is not canonical"
    if recomputed != document.get("bundle_hash"):
        return False, "bundle hash mismatch"
    return True, "ok"


def _chain(document: dict[str, Any]) -> tuple[bool, str]:
    raw_receipts = document.get("receipts")
    if not isinstance(raw_receipts, list):
        return False, "receipts are missing"
    parsed: list[Receipt] = []
    for item in raw_receipts:
        if not isinstance(item, dict):
            return False, "receipt is not an object"
        body = {key: value for key, value in item.items() if key != "excerpts"}
        try:
            parsed.append(Receipt.model_validate(body))
        except ValidationError:
            return False, "receipt does not parse"
    try:
        report = verify_receipts(parsed)
    except ChainError:
        return False, "chain is empty"
    if not report.ok:
        seq = report.failing_seq
        if seq is None:
            return False, report.detail
        return False, f"{report.detail} at seq {seq}"
    chain = document.get("chain")
    if not isinstance(chain, dict):
        return False, "chain is missing"
    if chain.get("head_hash") != parsed[-1].entry_hash:
        return False, "head_hash mismatch"
    if chain.get("run_id") != parsed[0].run_id:
        return False, "run_id mismatch"
    if chain.get("first_seq") != parsed[0].seq or chain.get("last_seq") != parsed[-1].seq:
        return False, "seq range mismatch"
    return True, "ok"


def _excerpts(document: dict[str, Any], memo: Memo, catalog: Catalog) -> tuple[bool, str]:
    receipts: dict[str, dict[str, Any]] = {}
    raw_receipts = document.get("receipts")
    if isinstance(raw_receipts, list):
        for item in raw_receipts:
            if isinstance(item, dict) and isinstance(item.get("receipt_id"), str):
                receipts[item["receipt_id"]] = item
    by_id = {claim.claim_id: claim for claim in memo.claims}
    for claim in memo.claims:
        binding = claim.binding
        if isinstance(binding, CalcBinding):
            if not _calc_matches(claim, by_id):
                return False, "calc mismatch"
            continue
        if not _receipt_claim_matches(claim, binding, receipts, catalog):
            return False, "excerpt mismatch"
    for entity in memo.entities:
        if not _entity_matches(entity.binding, entity.name, entity.subject.type, receipts, catalog):
            return False, "excerpt mismatch"
    return True, "ok"


def _receipt_claim_matches(
    claim: Claim,
    binding: ReceiptBinding,
    receipts: dict[str, dict[str, Any]],
    catalog: Catalog,
) -> bool:
    receipt = receipts.get(binding.receipt_id)
    if receipt is None:
        return False
    endpoint = receipt.get("endpoint_key")
    if not isinstance(endpoint, str):
        return False
    entry = find_entry(catalog, endpoint, binding.field_path)
    if entry is None or entry.binding != "claim":
        return False
    if entry.unit != claim.unit or entry.metric != claim.metric:
        return False
    if entry.subject_type != claim.subject.type:
        return False
    return _excerpt_has(receipt, binding.field_path, claim.value)


def _entity_matches(
    binding: ReceiptBinding,
    name: str,
    subject_type: str,
    receipts: dict[str, dict[str, Any]],
    catalog: Catalog,
) -> bool:
    receipt = receipts.get(binding.receipt_id)
    if receipt is None:
        return False
    endpoint = receipt.get("endpoint_key")
    if not isinstance(endpoint, str):
        return False
    entry = find_entry(catalog, endpoint, binding.field_path)
    if entry is None or entry.binding != "entity" or entry.subject_type != subject_type:
        return False
    return _excerpt_has(receipt, binding.field_path, name)


def _calc_matches(claim: Claim, by_id: dict[str, Claim]) -> bool:
    binding = claim.binding
    if not isinstance(binding, CalcBinding):
        return False
    try:
        if binding.fn_version != "v1":
            raise CalcError("calculator version is not pinned")
        get_calculator(binding.fn)
        if binding.fn == "top_n_share":
            if binding.n is not None and binding.n != len(binding.inputs):
                raise CalcError("n does not match inputs")
            shares = [Decimal(by_id[item].value) for item in binding.inputs]
            expected = canonical_json(top_n_share(shares)).decode("utf-8")
        else:
            inputs = {
                role: Decimal(by_id[item].value)
                for item, role in zip(binding.inputs, binding.roles, strict=True)
            }
            expected = canonical_json(get_calculator(binding.fn)(inputs)).decode("utf-8")
    except (CalcError, KeyError, InvalidOperation):
        return False
    return expected == claim.value


def _excerpt_has(receipt: dict[str, Any], path: str, value: str) -> bool:
    excerpts = receipt.get("excerpts")
    if not isinstance(excerpts, list):
        return False
    return any(
        isinstance(item, dict) and item.get("path") == path and item.get("value") == value
        for item in excerpts
    )


def _anchor_step(
    document: dict[str, Any],
    *,
    rpc: Rpc | None,
    offline: bool,
    allowed_signers: AbstractSet[str] | None,
    cache_ttl_s: float | None = None,
) -> tuple[Status, StepState, str, Readback | None]:
    anchor = document.get("anchor")
    if anchor is None:
        return "UNANCHORED", "skipped", "no anchor", None
    if not isinstance(anchor, dict):
        return "INVALID", "fail", "anchor is not an object", None
    signature = anchor.get("signature")
    signer = anchor.get("signer")
    if (
        not isinstance(signature, str)
        or signature == ""
        or not isinstance(signer, str)
        or signer == ""
    ):
        return "INVALID", "fail", "anchor is incomplete", None
    if offline or rpc is None:
        return "UNVERIFIED", "skipped", "offline", None
    try:
        signers = set(allowed_signers) if allowed_signers is not None else load_anchor_keys()
    except ValueError:
        return "UNVERIFIED", "fail", "anchor keys are missing", None
    try:
        expected = memo_text(str(document["bundle_hash"]))
    except MemoError:
        return "INVALID", "fail", "bundle hash is missing", None
    if cache_ttl_s is not None:
        cached = recall_fresh(str(signature), cache_ttl_s)
        if (
            cached is not None
            and cached.memo == expected
            and cached.signer in signers
            and _block_time_ok(document, cached.block_time)
        ):
            reference = datetime.now(UTC)
            block_time_text = (
                messages.format_block_time(cached.block_time, reference)
                if cached.block_time is not None
                else None
            )
            age = int(max(0.0, time.time() - (cached.read_epoch or 0.0)))
            metadata = Readback(
                slot=cached.slot,
                block_time=cached.block_time,
                block_time_text=block_time_text,
                commitment=cached.commitment,
                endpoint=cached.endpoint,
                signature=cached.signature,
                read_at=cached.read_at,
                cached=True,
                age_seconds=age,
            )
            return "VERIFIED", "ok", "ok", metadata
    try:
        fetched = fetch_memo(signature, rpc)
    except RpcError:
        return _stale_or_unverified(signature, absent=False)
    except MemoNotFound:
        return _stale_or_unverified(signature, absent=True)
    readback = classify_readback(expected, signer, signers, lambda: fetched)
    if readback == "UNVERIFIED":
        return _stale_or_unverified(signature, absent=False)
    if readback == "MISSING":
        return _stale_or_unverified(signature, absent=True)
    if readback in {"TAMPERED", "WRONG_SIGNER"}:
        return (
            "TAMPERED",
            "fail",
            "memo mismatch" if readback == "TAMPERED" else "signer mismatch",
            None,
        )
    if readback != "ok":
        return _stale_or_unverified(signature, absent=True)
    if not _block_time_ok(document, fetched.block_time):
        return "TAMPERED", "fail", "block time is before the receipts", None
    now = datetime.now(UTC)
    read_at = messages.format_utc(now)
    block_time_text = (
        messages.format_block_time(fetched.block_time, now)
        if fetched.block_time is not None
        else None
    )
    remember(
        signature,
        CachedRead(
            signature=signature,
            slot=fetched.slot,
            block_time=fetched.block_time,
            commitment="finalized",
            endpoint=fetched.endpoint,
            read_at=read_at,
            memo=fetched.memo,
            signer=fetched.signer,
            read_epoch=time.time(),
        ),
    )
    metadata = Readback(
        slot=fetched.slot,
        block_time=fetched.block_time,
        block_time_text=block_time_text,
        commitment="finalized",
        endpoint=fetched.endpoint,
        signature=signature,
        read_at=read_at,
    )
    return "VERIFIED", "ok", "ok", metadata


def _stale_or_unverified(
    signature: str, *, absent: bool
) -> tuple[Status, StepState, str, Readback | None]:
    """The failure path: a cached read becomes UNVERIFIED_STALE, never VERIFIED.

    ``absent`` is the reason this attempt failed. The client-facing sentence
    no longer says ``Retrying``; the ladder has already run.
    """
    _ = absent
    cached = recall(signature)
    if cached is not None:
        message = messages.stale_sentence(cached.read_at)
        block_time_text = (
            messages.format_block_time(cached.block_time) if cached.block_time is not None else None
        )
        metadata = Readback(
            slot=cached.slot,
            block_time=cached.block_time,
            block_time_text=block_time_text,
            commitment=cached.commitment,
            endpoint=cached.endpoint,
            signature=signature,
            read_at=cached.read_at,
        )
        return "UNVERIFIED_STALE", "fail", message, metadata
    message = messages.COULD_NOT_REACH
    return "UNVERIFIED", "fail", message, None


def _block_time_ok(document: dict[str, Any], block_time: int | None) -> bool:
    if block_time is None:
        return True
    latest: int | None = None
    receipts = document.get("receipts")
    if not isinstance(receipts, list):
        return False
    for receipt in receipts:
        if not isinstance(receipt, dict):
            return False
        raw = receipt.get("fetched_at")
        if not isinstance(raw, str):
            return False
        try:
            stamp = _unix(raw)
        except ValueError:
            return False
        if latest is None or stamp > latest:
            latest = stamp
    return latest is not None and block_time >= latest


def _unix(value: str) -> int:
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    stamp = datetime.fromisoformat(text)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=UTC)
    return int(stamp.timestamp())


def _hex64(value: object) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(char in _HEX64 for char in value)

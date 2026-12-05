"""Hand-built memo from the recorded Bonk files. No network and no printed values."""

from __future__ import annotations

import inspect
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from proofline.canonical import loads
from proofline.claims.assemble import AssembleError, assemble_recorded_memo, greatest_index
from proofline.claims.models import CalcBinding, ReceiptBinding
from proofline.coingecko.catalog import load_catalog, resolve_pointer
from proofline.firewall.engine import check
from proofline.ledger.store import Ledger
from proofline.verifier.tolerances import load_tolerances

_ROOT = Path(__file__).resolve().parents[1]
_RECORDED = _ROOT / "tests" / "fixtures" / "recorded"
_MINT = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
_RUN = "bonk-hand"


def test_greatest_index_picks_the_only_maximum() -> None:
    assert greatest_index([Decimal(1), Decimal(3), Decimal(2)]) == 1
    assert greatest_index([Decimal(9), Decimal(1), Decimal(1)]) == 0
    assert greatest_index([Decimal(5), Decimal(5), Decimal(9)]) == 2
    try:
        greatest_index([Decimal(5), Decimal(5)])
    except AssembleError as exc:
        assert "tie" in str(exc)
    else:
        raise AssertionError("tie was accepted")


def test_assembler_does_not_touch_the_clock_or_the_network() -> None:
    source = inspect.getsource(inspect.getmodule(assemble_recorded_memo))
    assert "datetime.now" not in source
    assert "json.loads" not in source
    assert "httpx" not in source


def test_hand_built_bonk_memo_passes(tmp_path: Path) -> None:
    assembled, ledger = _assemble(tmp_path)
    memo = assembled.memo
    result = check(
        memo,
        ledger,
        load_catalog(),
        load_tolerances(),
        _stamp(assembled.recorded_at),
    )

    assert result.ok, [(item.rule, item.detail) for item in result.violations]
    assert result.violations == []
    holder_ids = [claim.claim_id for claim in memo.claims if claim.metric == "holder_share_pct"]
    assert result.warnings == holder_ids
    assert len(holder_ids) == 10

    fdv = next(claim for claim in memo.claims if claim.metric == "fdv_usd")
    market_cap = next(claim for claim in memo.claims if claim.metric == "market_cap_usd")
    pool = next(claim for claim in memo.claims if claim.metric == "pool_liquidity_usd")
    assert isinstance(fdv.binding, ReceiptBinding)
    assert isinstance(market_cap.binding, ReceiptBinding)
    assert isinstance(pool.binding, ReceiptBinding)
    assert fdv.binding.field_path == "/data/attributes/fdv_usd"
    assert market_cap.binding.field_path == "/data/attributes/market_cap_usd"
    assert market_cap.binding.field_path != fdv.binding.field_path
    assert all(
        not isinstance(claim.binding, CalcBinding) or claim.binding.fn == "top_n_share"
        for claim in memo.claims
    )

    expected = _independent_pool_path()
    assert pool.binding.field_path == expected
    assert pool.binding.field_path != "/data/0/attributes/reserve_in_usd"
    assert pool.subject.type == "solana_pool"
    pool_receipt = ledger.get(pool.binding.receipt_id)
    assert pool_receipt.subject.type == "solana_mint"
    assert pool_receipt.subject.id == _MINT

    receipts = ledger.list_run(memo.run_id)
    assert [receipt.endpoint_key for receipt in receipts] == [
        "search",
        "onchain_token",
        "onchain_token_pools",
        "onchain_top_holders",
        "onchain_token_info",
    ]
    cited = {
        claim.binding.receipt_id
        for claim in memo.claims
        if isinstance(claim.binding, ReceiptBinding)
    }
    cited.add(memo.entities[0].binding.receipt_id)
    assert receipts[0].receipt_id not in cited
    assert memo.resolution.status == "mint_given"
    assert memo.resolution.search_receipt_id is None
    assert memo.entities[0].binding.field_path == "/data/attributes/is_honeypot"
    assert memo.model.name == "hand-built"


def test_digit_outside_a_placeholder_is_fw01(tmp_path: Path) -> None:
    assembled, ledger = _assemble(tmp_path)
    payload = assembled.memo.model_dump(mode="json", by_alias=True)
    for line in payload["lines"]:
        if line["line_id"] == "price_usd":
            line["status"] = "unavailable"
            line["claim_id"] = None
    payload["unavailable"] = [
        {"line_id": "price_usd", "text": "not available from CoinGecko 1"}
    ]
    result = _check_payload(payload, ledger, assembled.recorded_at)
    assert "FW-01" in {item.rule for item in result.violations}


def test_one_digit_value_change_is_fw05(tmp_path: Path) -> None:
    assembled, ledger = _assemble(tmp_path)
    payload = assembled.memo.model_dump(mode="json", by_alias=True)
    price_id = ""
    for claim in payload["claims"]:
        if claim["metric"] == "price_usd":
            price_id = claim["claim_id"]
            claim["value"] = _flip_last_digit(claim["value"])
    result = _check_payload(payload, ledger, assembled.recorded_at)
    matched = {item.rule for item in result.violations if item.claim_id == price_id}
    assert "FW-05" in matched


def test_market_cap_on_the_fdv_path_is_fw06(tmp_path: Path) -> None:
    assembled, ledger = _assemble(tmp_path)
    payload = assembled.memo.model_dump(mode="json", by_alias=True)
    market_id = ""
    for claim in payload["claims"]:
        if claim["metric"] != "market_cap_usd":
            continue
        market_id = claim["claim_id"]
        receipt = ledger.get(claim["binding"]["receipt_id"])
        body = loads(ledger.get_body(receipt.response_sha256))
        node = resolve_pointer(body, "/data/attributes/fdv_usd")
        assert isinstance(node, str)
        claim["value"] = node
        claim["binding"]["field_path"] = "/data/attributes/fdv_usd"
    result = _check_payload(payload, ledger, assembled.recorded_at)
    matched = {item.rule for item in result.violations if item.claim_id == market_id}
    assert matched == {"FW-06"}


def _assemble(tmp_path: Path):
    ledger = Ledger(tmp_path / "ledger.sqlite")
    assembled = assemble_recorded_memo(
        _RECORDED,
        ledger,
        load_catalog(),
        mint=_MINT,
        run_id=_RUN,
    )
    return assembled, ledger


def _check_payload(payload: dict[str, object], ledger: Ledger, recorded_at: str):
    return check(payload, ledger, load_catalog(), load_tolerances(), _stamp(recorded_at))


def _stamp(value: str) -> datetime:
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    parsed = datetime.fromisoformat(text)
    assert parsed.tzinfo is not None
    return parsed


def _flip_last_digit(value: str) -> str:
    chars = list(value)
    for index in range(len(chars) - 1, -1, -1):
        if chars[index].isdigit():
            chars[index] = "0" if chars[index] != "0" else "1"
            return "".join(chars)
    raise AssertionError("value has no digit")


def _independent_pool_path() -> str:
    document = loads((_RECORDED / f"{_MINT}-onchain_token_pools.json").read_text(encoding="utf-8"))
    assert isinstance(document, dict)
    body = document["body"]
    assert isinstance(body, dict)
    rows = body["data"]
    assert isinstance(rows, list)
    values: list[Decimal] = []
    for row in rows:
        assert isinstance(row, dict)
        attributes = row["attributes"]
        assert isinstance(attributes, dict)
        raw = attributes["reserve_in_usd"]
        assert isinstance(raw, str)
        values.append(Decimal(raw))
    best = max(values)
    matches = [index for index, value in enumerate(values) if value == best]
    assert len(matches) == 1
    assert matches[0] != 0
    return f"/data/{matches[0]}/attributes/reserve_in_usd"

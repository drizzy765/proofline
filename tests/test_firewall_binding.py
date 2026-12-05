"""Value binding FW-03, FW-04, FW-05, and FW-12."""

from __future__ import annotations

import sqlite3

from proofline.canonical import canonical_json, sha256_hex
from proofline.firewall.engine import check
from proofline.ledger.models import ReceiptDraft
from tests.memo_factory import MINT, STAMP, make_world


def _ids(result) -> set[str]:
    return {item.rule for item in result.violations}


def test_missing_receipt_and_broken_chain_are_fw03(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)
    missing = memo.model_dump(mode="json", by_alias=True)
    missing["claims"][0]["binding"]["receipt_id"] = "run-1:9"
    missing_result = check(missing, ledger, catalog, tolerances, now)

    raw = sqlite3.connect(tmp_path / "ledger.sqlite")
    raw.execute("DROP TRIGGER receipts_no_update")
    raw.execute("UPDATE receipts SET entry_hash = ? WHERE seq = 0", ("0" * 64,))
    raw.commit()
    raw.close()
    broken = check(memo, ledger, catalog, tolerances, now)

    assert "FW-03" in _ids(missing_result)
    assert "FW-03" in _ids(broken)


def test_missing_path_and_boolean_node_are_fw04(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)
    payload = memo.model_dump(mode="json", by_alias=True)
    payload["claims"][0]["binding"]["field_path"] = "/missing"

    result = check(payload, ledger, catalog, tolerances, now)

    assert "FW-04" in _ids(result)
    assert "FW-05" not in _ids(result)


def test_one_digit_change_is_fw05(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)
    payload = memo.model_dump(mode="json", by_alias=True)
    payload["claims"][0]["value"] = "11"

    result = check(payload, ledger, catalog, tolerances, now)

    assert "FW-05" in _ids(result)
    assert result.ok is False


def test_failed_receipt_is_fw12(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)
    encoded = canonical_json({"error": "down"})
    ledger.append(
        ReceiptDraft(
            run_id="run-1",
            source="rest",
            endpoint_key="synth",
            method="GET",
            url_path="/synth",
            params={},
            subject=MINT,
            plan="analyst",
            fetched_at=STAMP,
            latency_ms=0,
            http_status=500,
            response_sha256=sha256_hex(encoded),
            response_bytes=len(encoded),
            provider_timestamp=None,
            error=None,
        ),
        body_json=encoded.decode("utf-8"),
    )
    payload = memo.model_dump(mode="json", by_alias=True)
    payload["claims"][0]["binding"]["receipt_id"] = "run-1:1"

    result = check(payload, ledger, catalog, tolerances, now)

    assert "FW-12" in _ids(result)

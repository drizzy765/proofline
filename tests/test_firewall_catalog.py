"""Catalog binding FW-06, FW-07, FW-08, and FW-09."""

from __future__ import annotations

from datetime import timedelta

from proofline.firewall.binding import check_subject_type
from proofline.firewall.engine import check
from tests.memo_factory import NOW, make_world


def _ids(result) -> set[str]:
    return {item.rule for item in result.violations}


def test_mislabeled_path_is_fw06(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)
    payload = memo.model_dump(mode="json", by_alias=True)
    payload["claims"][1]["binding"]["field_path"] = "/fdv"
    payload["claims"][1]["value"] = "30"

    result = check(payload, ledger, catalog, tolerances, now)

    assert "FW-06" in _ids(result)
    assert "FW-05" not in _ids(result)


def test_wrong_unit_is_fw07(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)
    payload = memo.model_dump(mode="json", by_alias=True)
    payload["claims"][0]["unit"] = "percent"

    result = check(payload, ledger, catalog, tolerances, now)

    assert "FW-07" in _ids(result)


def test_ticker_and_pool_mismatch_are_fw08(tmp_path) -> None:
    assert check_subject_type("ticker", "c1")[0].rule == "FW-08"

    memo, ledger, catalog, tolerances, now = make_world(tmp_path)
    payload = memo.model_dump(mode="json", by_alias=True)
    payload["claims"][3]["subject"] = {"type": "solana_pool", "id": "other"}

    result = check(payload, ledger, catalog, tolerances, now)

    assert "FW-08" in _ids(result)


def test_pool_row_echo_can_differ_from_the_mint_receipt(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)

    result = check(memo, ledger, catalog, tolerances, now)

    assert result.ok is True


def test_stale_and_shifted_as_of_are_fw09(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)
    stale = check(memo, ledger, catalog, tolerances, now + timedelta(seconds=301))
    shifted = memo.model_dump(mode="json", by_alias=True)
    shifted["claims"][0]["as_of"] = "2026-12-04T23:59:59Z"
    shifted_result = check(shifted, ledger, catalog, tolerances, NOW)

    assert "FW-09" in _ids(stale)
    assert "FW-09" in _ids(shifted_result)
    assert all(item.claim_id == "c1" for item in stale.violations if item.rule == "FW-09")

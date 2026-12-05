"""FW-10 calculator checks and fail-closed FW-99."""

from __future__ import annotations

from proofline.firewall.engine import check
from tests.memo_factory import make_world


def _ids(result) -> set[str]:
    return {item.rule for item in result.violations}


def test_wrong_top_n_share_is_fw10(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)
    payload = memo.model_dump(mode="json", by_alias=True)
    for claim in payload["claims"]:
        if claim["claim_id"] == "c5":
            claim["value"] = "41"

    result = check(payload, ledger, catalog, tolerances, now)

    assert "FW-10" in _ids(result)


def test_fdv_calculator_is_rejected_when_the_field_is_bound(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)
    payload = memo.model_dump(mode="json", by_alias=True)
    payload["claims"].append(
        {
            "claim_id": "c7",
            "metric": "fdv_usd",
            "value": "30",
            "unit": "usd",
            "subject": {"type": "solana_mint", "id": "mint"},
            "as_of": "2026-12-05T00:00:00Z",
            "binding": {
                "kind": "calc",
                "fn": "fdv",
                "fn_version": "v1",
                "inputs": ["c1"],
                "roles": ["price"],
                "n": None,
            },
        }
    )
    payload["lines"][2]["claim_id"] = "c7"

    result = check(payload, ledger, catalog, tolerances, now)

    assert "FW-10" in _ids(result)


def test_liquidity_ratio_on_a_line_is_fw10(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)
    payload = memo.model_dump(mode="json", by_alias=True)
    payload["claims"].append(
        {
            "claim_id": "c8",
            "metric": "ratio",
            "value": "0.25",
            "unit": "ratio",
            "subject": {"type": "solana_mint", "id": "mint"},
            "as_of": "2026-12-05T00:00:00Z",
            "binding": {
                "kind": "calc",
                "fn": "liquidity_to_mcap",
                "fn_version": "v1",
                "inputs": ["c4", "c2"],
                "roles": ["liquidity", "mcap"],
                "n": None,
            },
        }
    )
    payload["lines"][3]["claim_id"] = "c8"

    result = check(payload, ledger, catalog, tolerances, now)

    assert "FW-10" in _ids(result)


def test_raised_rule_is_fw99(tmp_path, monkeypatch) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)

    def boom(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr("proofline.firewall.rules.structural", boom)
    result = check(memo, ledger, catalog, tolerances, now)

    assert result.ok is False
    assert result.violations[0].rule == "FW-99"
    assert "boom" not in result.violations[0].detail

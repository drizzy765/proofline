"""Calculator table tests. Inputs are synthetic decimals."""

from __future__ import annotations

from decimal import Decimal

import pytest

from proofline.claims.calc import CalcError, fdv, get_calculator, liquidity_to_mcap, top_n_share


def test_fdv_edges() -> None:
    assert fdv({"price": Decimal(0), "total_supply": Decimal(5)}) == Decimal(0)
    assert fdv({"price": Decimal(-2), "total_supply": Decimal(4)}) == Decimal(-8)
    assert fdv({"price": Decimal(3), "max_supply": Decimal(2)}) == Decimal(6)

    with pytest.raises(CalcError, match="missing"):
        fdv({"total_supply": Decimal(1)})


def test_top_n_share_sums_and_rejects_empty() -> None:
    assert top_n_share([Decimal(1), Decimal("2.5"), Decimal("-0.5")]) == Decimal(3)

    with pytest.raises(CalcError, match="missing"):
        top_n_share([])


def test_liquidity_ratio_and_zero_market_cap() -> None:
    assert liquidity_to_mcap({"liquidity": Decimal(1), "mcap": Decimal(4)}) == Decimal("0.25")

    with pytest.raises(CalcError, match="zero"):
        liquidity_to_mcap({"liquidity": Decimal(1), "mcap": Decimal(0)})

    assert liquidity_to_mcap({"liquidity": Decimal(1), "mcap": Decimal(3)}) == Decimal(
        "0.3333333333333333333333333333"
    )


def test_unknown_calculator_is_rejected() -> None:
    with pytest.raises(CalcError, match="unknown"):
        get_calculator("price_gap_pct")

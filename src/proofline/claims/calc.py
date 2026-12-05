"""Whitelisted calculators. Each returns the exact ``Decimal`` the formula produces.

Version ``v1`` does not quantize. ``fdv`` is price times supply. ``top_n_share``
sums holder shares. ``liquidity_to_mcap`` divides liquidity by market cap and
rejects a zero market cap or a quotient that cannot be represented exactly.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal, DivisionByZero, InvalidOperation
from typing import Any


class CalcError(Exception):
    """A calculator input is missing, unknown, or not an exact decimal."""


def fdv(inputs: Mapping[str, Decimal]) -> Decimal:
    """Return price times supply.

    ``max_supply`` is used when both supply keys are present. A missing price
    or supply raises ``CalcError``.
    """
    if "price" not in inputs:
        raise CalcError("missing input")
    if "max_supply" in inputs:
        supply = inputs["max_supply"]
    elif "total_supply" in inputs:
        supply = inputs["total_supply"]
    else:
        raise CalcError("missing input")
    return inputs["price"] * supply


def top_n_share(shares: list[Decimal]) -> Decimal:
    """Sum holder shares. An empty list raises ``CalcError``."""
    if not shares:
        raise CalcError("missing input")
    total = Decimal(0)
    for share in shares:
        total += share
    return total


def liquidity_to_mcap(inputs: Mapping[str, Decimal]) -> Decimal:
    """Return liquidity divided by market cap.

    A zero market cap, a missing input, or an inexact quotient raises ``CalcError``.
    """
    if "liquidity" not in inputs or "mcap" not in inputs:
        raise CalcError("missing input")
    mcap = inputs["mcap"]
    if mcap == 0:
        raise CalcError("market cap is zero")
    try:
        result = inputs["liquidity"] / mcap
    except (InvalidOperation, DivisionByZero) as exc:
        raise CalcError("market cap is zero") from exc
    if result * mcap != inputs["liquidity"]:
        raise CalcError("inexact division")
    return result


REGISTRY: dict[str, Any] = {
    "fdv": fdv,
    "top_n_share": top_n_share,
    "liquidity_to_mcap": liquidity_to_mcap,
}


def get_calculator(name: str) -> Any:
    """Return one whitelisted function. An unknown name raises ``CalcError``."""
    try:
        return REGISTRY[name]
    except KeyError as exc:
        raise CalcError(f"unknown calculator: {name}") from exc

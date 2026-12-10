"""Classify a CoinGecko ``/search`` body.

Coin fields are the ones in the Pro OpenAPI schema on
https://docs.coingecko.com/reference/search-data as read on 2026-12-09:
``id``, ``name``, ``api_symbol``, ``symbol``, ``market_cap_rank``, ``thumb``,
and ``large``. That schema has no Solana mint. A single coin is unresolved.
Two or more coins are ambiguous. ``market_cap_rank`` is not copied onto a
candidate.
"""

from __future__ import annotations

from proofline.agent.results import Ambiguous, Unresolved
from proofline.claims.models import Candidate


def classify_search(body: object) -> Ambiguous | Unresolved:
    """Return ``ambiguous`` or ``unresolved``. Never returns a mint.

    A body that is not an object, a missing ``coins`` list, a coin that is
    not an object, or a coin without string ``name`` and ``symbol`` is
    unresolved. One well-formed coin is unresolved because the schema has
    no mint field.
    """
    coins = _coins(body)
    if coins is None or len(coins) <= 1:
        return Unresolved()
    candidates: list[Candidate] = []
    for coin in coins:
        candidate = _candidate(coin)
        if candidate is None:
            return Unresolved()
        candidates.append(candidate)
    return Ambiguous(candidates=candidates)


def _coins(body: object) -> list[object] | None:
    if not isinstance(body, dict):
        return None
    coins = body.get("coins")
    if not isinstance(coins, list):
        return None
    return coins


def _candidate(coin: object) -> Candidate | None:
    if not isinstance(coin, dict):
        return None
    name = coin.get("name")
    symbol = coin.get("symbol")
    coin_id = coin.get("id")
    if not isinstance(name, str) or not isinstance(symbol, str):
        return None
    if coin_id is not None and not isinstance(coin_id, str):
        return None
    return Candidate(name=name, symbol=symbol, coin_id=coin_id, solana_mint=None)

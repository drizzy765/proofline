"""Recorded memos the replay path can resolve to, without a CoinGecko key.

These are the anchored bundles under ``examples/bundles``. Replay resolves a
mint or a ticker (case-insensitive) to one of them and redirects, so a judge
never gets a bare 400 and every memo they reach carries a real Solana anchor.
"""

from __future__ import annotations

from typing import TypedDict


class RecordedMemo(TypedDict):
    report_id: str
    name: str
    symbol: str
    mint: str
    tickers: list[str]


RECORDED_MEMOS: list[RecordedMemo] = [
    {
        "report_id": "hand-built",
        "name": "Bonk",
        "symbol": "BONK",
        "mint": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
        "tickers": ["bonk"],
    },
    {
        "report_id": "01a26f82-3781-78d5-bce3-bc7c13e4d913",
        "name": "Bonk re-read",
        "symbol": "BONK",
        "mint": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
        "tickers": [],
    },
    {
        "report_id": "01a2660d-de1e-7fa3-b630-a26aecb2e507",
        "name": "dogwifhat",
        "symbol": "WIF",
        "mint": "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm",
        "tickers": ["dogwifhat", "wif"],
    },
    {
        "report_id": "01a2660d-6e70-7a22-9bb1-9c5ede23c4ac",
        "name": "SLERF",
        "symbol": "SLERF",
        "mint": "7BgBvyjrZX1YKz4oh9mjb8ZScatkkwb8DzFx7LoiVkM3",
        "tickers": ["slerf", "slf"],
    },
]


def resolve_recorded(query: str) -> RecordedMemo | None:
    """Match a mint or ticker (case-insensitive) to a recorded memo."""
    q = query.strip().lower()
    if not q:
        return None
    for memo in RECORDED_MEMOS:
        if q == memo["mint"].lower():
            return memo
        if q in {ticker.lower() for ticker in memo["tickers"]}:
            return memo
    return None


def name_symbol(mint: str) -> tuple[str, str] | None:
    """Return ``(name, symbol)`` for a recorded mint, or None when unknown."""
    memo = resolve_recorded(mint)
    if memo is None:
        return None
    return memo["name"], memo["symbol"]


def display_title(name: str | None, symbol: str | None) -> str | None:
    """``Bonk · BONK``, but ``SLERF`` once when the name and symbol are identical."""
    if not name:
        return None
    if not symbol or name == symbol:
        return name
    return f"{name} · {symbol}"

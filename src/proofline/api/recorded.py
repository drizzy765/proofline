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
    coingecko_id: str | None


RECORDED_MEMOS: list[RecordedMemo] = [
    {
        "report_id": "hand-built",
        "name": "Bonk",
        "symbol": "BONK",
        "mint": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
        "tickers": ["bonk"],
        "coingecko_id": "bonk",
    },
    {
        "report_id": "01a26f82-3781-78d5-bce3-bc7c13e4d913",
        "name": "Bonk re-read",
        "symbol": "BONK",
        "mint": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
        "tickers": [],
        "coingecko_id": "bonk",
    },
    {
        "report_id": "01a2660d-de1e-7fa3-b630-a26aecb2e507",
        "name": "dogwifhat",
        "symbol": "WIF",
        "mint": "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm",
        "tickers": ["dogwifhat", "wif"],
        "coingecko_id": None,
    },
    {
        "report_id": "01a2660d-6e70-7a22-9bb1-9c5ede23c4ac",
        "name": "SLERF",
        "symbol": "SLERF",
        "mint": "7BgBvyjrZX1YKz4oh9mjb8ZScatkkwb8DzFx7LoiVkM3",
        "tickers": ["slerf", "slf"],
        "coingecko_id": None,
    },
    {
        "report_id": "01a26f89-ef73-7960-83e2-8dea8590a705",
        "name": "POPCAT",
        "symbol": "POPCAT",
        "mint": "7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr",
        "tickers": ["popcat"],
        "coingecko_id": None,
    },
    {
        "report_id": "01a26f8a-2454-7d52-a0f7-634c1d92a16e",
        "name": "MEW",
        "symbol": "MEW",
        "mint": "MEW1gQWJ3nEXg2qgERiKu7FAFj79PHvQVREQUzScPP5",
        "tickers": ["mew"],
        "coingecko_id": None,
    },
    {
        "report_id": "01a26f8a-5528-72d3-b364-48f02e2178a2",
        "name": "PNUT",
        "symbol": "PNUT",
        "mint": "2qEHjDLDLbuBgRYvsxhc5D6uDWAivNFZGan56P1tpump",
        "tickers": ["pnut"],
        "coingecko_id": None,
    },
    {
        "report_id": "01a26f8a-82b4-7cb8-8da9-043a2363db73",
        "name": "BOME",
        "symbol": "BOME",
        "mint": "ukHH6c7mMyiWCf1b9pnWe25TSpkDDt3H5pQZgZ74J82",
        "tickers": ["bome"],
        "coingecko_id": None,
    },
    {
        "report_id": "01a26f8a-b454-7365-96c7-d24684ec29f8",
        "name": "Fartcoin",
        "symbol": "Fartcoin",
        "mint": "9BB6NFEcjBCtnNLFko2FqVQBq8HHM13kCyYcdQbgpump",
        "tickers": ["fartcoin"],
        "coingecko_id": None,
    },
    {
        "report_id": "01a26f8a-e55c-7b03-93cb-ec34defb4865",
        "name": "GIGA",
        "symbol": "GIGA",
        "mint": "63LfDmNb3MQ8mw9MtZ2To9bEA2M71kZUUGq5tiJxcqj9",
        "tickers": ["giga"],
        "coingecko_id": None,
    },
    {
        "report_id": "01a26f8b-1654-7dc8-9b45-93be3bbd1d99",
        "name": "PONKE",
        "symbol": "PONKE",
        "mint": "5z3EqYQo9HiCEs3R84RCDMu2n7anpDMxRhdK8PSWmrRC",
        "tickers": ["ponke"],
        "coingecko_id": None,
    },
]


def unique_mints() -> list[RecordedMemo]:
    """One recorded memo per mint, in catalog order. Skips freshness re-reads."""
    seen: set[str] = set()
    unique: list[RecordedMemo] = []
    for memo in RECORDED_MEMOS:
        if memo["mint"] in seen:
            continue
        seen.add(memo["mint"])
        unique.append(memo)
    return unique


def unique_mint_count() -> int:
    """How many distinct mints replay can resolve."""
    return len(unique_mints())


def grouped_memos() -> list[dict[str, object]]:
    """Recorded memos grouped by mint, newest read last.

    The first read is the canonical memo a candidate resolves to. A second
    read of the same mint (a freshness re-read) stays in that group instead of
    rendering as a sibling token.
    """
    groups: list[dict[str, object]] = []
    index: dict[str, dict[str, object]] = {}
    for memo in RECORDED_MEMOS:
        group = index.get(memo["mint"])
        if group is None:
            group = {
                "mint": memo["mint"],
                "name": memo["name"],
                "symbol": memo["symbol"],
                "share_path": f"/r/{memo['report_id']}",
                "reads": [],
            }
            index[memo["mint"]] = group
            groups.append(group)
        reads = group["reads"]
        assert isinstance(reads, list)
        reads.append(memo)
    return groups


def recorded_for_coin_id(coin_id: str | None) -> RecordedMemo | None:
    """Recorded memo for a CoinGecko id, or None. Never guesses a ticker."""
    if coin_id is None:
        return None
    wanted = coin_id.strip().lower()
    if wanted == "":
        return None
    for memo in RECORDED_MEMOS:
        known = memo["coingecko_id"]
        if known is not None and known.lower() == wanted:
            return memo
    return None


def live_free_queries() -> list[str]:
    """Inputs that may start a live run without the judge passcode.

    The ten recorded mints, plus the tickers replay already resolves to them.
    The live run still uses the recorded mint, so a ticker never guesses.
    """
    out: list[str] = []
    seen: set[str] = set()
    for memo in RECORDED_MEMOS:
        for query in (memo["mint"], *memo["tickers"]):
            key = query.strip().lower()
            if key == "" or key in seen:
                continue
            seen.add(key)
            out.append(key)
    return out


def candidate_view(name: str, symbol: str, coin_id: str | None) -> dict[str, object]:
    """One ambiguous candidate with the recorded memo it can open, if any."""
    recorded = recorded_for_coin_id(coin_id)
    return {
        "name": name,
        "symbol": symbol,
        "coin_id": coin_id,
        "recorded": recorded is not None,
        "report_id": recorded["report_id"] if recorded is not None else None,
    }


def replay_help() -> str:
    """Unknown-input copy. Names every distinct recorded token."""
    names = [memo["name"] for memo in unique_mints()]
    if len(names) >= 3:
        listed = ", ".join(names[:-1]) + f" and {names[-1]}"
    else:
        listed = " and ".join(names)
    return f"Replay has {listed}. Paste one of those, or start a live run."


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

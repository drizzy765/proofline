"""Tell a mint from a ticker, and read candidates from a search body.

A string that ``solders`` accepts is a mint. Anything else is a ticker.
Search coins are the objects in ``coins``. CoinGecko's search schema, confirmed
2026-12-07 from https://docs.coingecko.com/reference/search-data, has no Solana
mint field. ``solana_mint`` stays empty unless that field is added after a
recorded response shows it. This module does not choose a row.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from solders.pubkey import Pubkey

from proofline.canonical import CanonicalError, loads
from proofline.claims.models import Candidate

_SLUG = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class ResolveError(Exception):
    """The query or the search receipt cannot be used. The message has no secrets."""


def classify(raw: str) -> tuple[Literal["solana_mint", "ticker"], str]:
    """Return the kind and the stripped query.

    Raises ``ResolveError`` when the query is empty.
    """
    text = raw.strip()
    if text == "":
        raise ResolveError("query is empty")
    try:
        Pubkey.from_string(text)
    except ValueError:
        return "ticker", text
    return "solana_mint", text


def coins_from_search(body: dict[str, object]) -> list[Candidate]:
    """Read ``coins`` into candidates. Extra fields, including any mint, are ignored.

    Raises ``ResolveError`` when ``coins`` is missing or a coin lacks name, symbol, or id.
    """
    coins = body.get("coins")
    if not isinstance(coins, list):
        raise ResolveError("search body has no coins list")
    found: list[Candidate] = []
    for coin in coins:
        if not isinstance(coin, dict):
            raise ResolveError("search coin is not an object")
        name = coin.get("name")
        symbol = coin.get("symbol")
        coin_id = coin.get("id")
        if not isinstance(name, str) or name == "":
            raise ResolveError("search coin name is missing")
        if not isinstance(symbol, str) or symbol == "":
            raise ResolveError("search coin symbol is missing")
        if not isinstance(coin_id, str) or coin_id == "":
            raise ResolveError("search coin id is missing")
        found.append(Candidate(name=name, symbol=symbol, coin_id=coin_id, solana_mint=None))
    return found


def resolution_for(candidates: list[Candidate]) -> Literal["ambiguous", "unresolved", "resolved"]:
    """More than one coin is ambiguous. A mint is required before a coin is resolved."""
    if len(candidates) > 1:
        return "ambiguous"
    if len(candidates) == 1 and candidates[0].solana_mint:
        return "resolved"
    return "unresolved"


def search_path(recorded_dir: Path, ticker: str) -> Path:
    """Path of the saved search file for ``ticker``.

    Raises ``ResolveError`` when ``ticker`` is not a safe file name.
    """
    if _SLUG.fullmatch(ticker) is None:
        raise ResolveError("No saved search receipt for that ticker.")
    path = (recorded_dir / f"{ticker}-search.json").resolve()
    root = recorded_dir.resolve()
    if path.parent != root:
        raise ResolveError("No saved search receipt for that ticker.")
    return path


def load_search_file(path: Path, ticker: str) -> tuple[str, str, dict[str, object]]:
    """Return label, timestamp, and body for one saved search file.

    ``label`` must be ``recorded`` or ``synthetic``. Raises ``ResolveError``
    when the file does not match ``ticker``.
    """
    try:
        parsed = loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, CanonicalError):
        raise ResolveError("No saved search receipt for that ticker.") from None
    if not isinstance(parsed, dict):
        raise ResolveError("No saved search receipt for that ticker.")
    label = parsed.get("label")
    if label not in {"recorded", "synthetic"}:
        raise ResolveError("saved search receipt is not labelled")
    if parsed.get("endpoint_key") != "search":
        raise ResolveError("saved search receipt is not a search")
    if parsed.get("params") != {"query": ticker}:
        raise ResolveError("saved search receipt does not match the ticker")
    if parsed.get("url_path") != "/search":
        raise ResolveError("saved search receipt path does not match")
    if parsed.get("http_status") != 200 or parsed.get("error") is not None:
        raise ResolveError("saved search receipt did not succeed")
    stamp = parsed.get("recorded_at")
    body = parsed.get("body")
    if not isinstance(stamp, str) or stamp == "" or not isinstance(body, dict):
        raise ResolveError("saved search receipt is incomplete")
    return str(label), stamp, body

"""Recorded CoinGecko /search receipts for ticker replay.

Live search is unchanged. Replay reads labelled recorded fixtures so a judge
can type a ticker without a CoinGecko key. A fixture with more than one coin
and no recorded memo is ambiguous: candidates only, no market figures.
"""

from __future__ import annotations

from typing import Any

from proofline.api.recorded import resolve_recorded
from proofline.canonical import loads
from proofline.claims.models import Candidate
from proofline.paths import RECORDED_DIR
from proofline.timestamps import format_iso_stamp

_SAFE = set("abcdefghijklmnopqrstuvwxyz0123456789-")
_BASE58 = set("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")


def is_ticker_query(query: str) -> bool:
    """True when the paste is not a base58 mint."""
    text = query.strip()
    if text == "":
        return False
    return not (32 <= len(text) <= 44 and all(char in _BASE58 for char in text))


def ticker_slug(query: str) -> str:
    """Lowercase ticker used as a fixture filename. Empty when unsafe."""
    slug = query.strip().lower()
    if slug == "" or any(char not in _SAFE for char in slug):
        return ""
    return slug


def load_search_document(query: str) -> dict[str, Any] | None:
    """Return the recorded search document, or None when no fixture exists."""
    slug = ticker_slug(query)
    if slug == "":
        return None
    path = RECORDED_DIR / f"ticker-{slug}-search.json"
    if not path.is_file():
        return None
    try:
        parsed = loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return None
    if not isinstance(parsed, dict):
        return None
    if parsed.get("label") != "recorded" or parsed.get("endpoint_key") != "search":
        return None
    return parsed


def search_coins(document: dict[str, Any]) -> list[dict[str, Any]]:
    """Well-formed coin rows from a search body. Other rows are dropped."""
    body = document.get("body")
    if not isinstance(body, dict):
        return []
    coins = body.get("coins")
    if not isinstance(coins, list):
        return []
    rows: list[dict[str, Any]] = []
    for coin in coins:
        if not isinstance(coin, dict):
            continue
        name = coin.get("name")
        symbol = coin.get("symbol")
        coin_id = coin.get("id")
        if not isinstance(name, str) or not isinstance(symbol, str):
            continue
        rows.append(
            {
                "name": name,
                "symbol": symbol,
                "coin_id": coin_id if isinstance(coin_id, str) else None,
            }
        )
    return rows


def search_candidates(query: str) -> list[Candidate] | None:
    """Candidates from a recorded search. None when no fixture is on disk."""
    document = load_search_document(query)
    if document is None:
        return None
    return [
        Candidate(name=row["name"], symbol=row["symbol"], coin_id=row["coin_id"])
        for row in search_coins(document)
    ]


def receipt_for_report(report_id: str, via: str) -> dict[str, Any] | None:
    """Search receipt when ``via`` is a ticker that resolves to this report."""
    if via.strip() == "":
        return None
    recorded = resolve_recorded(via)
    if recorded is None or recorded["report_id"] != report_id:
        return None
    if not is_ticker_query(via):
        return None
    return ticker_receipt(via, chosen_id=recorded["coingecko_id"])


def ticker_receipt(query: str, *, chosen_id: str | None) -> dict[str, Any] | None:
    """Bound search summary: query, count, chosen id, timestamp.

    ``chosen_id`` must appear in the fixture coins. A missing id is omitted
    rather than guessed.
    """
    document = load_search_document(query)
    if document is None:
        return None
    coins = search_coins(document)
    as_of = document.get("recorded_at")
    if not isinstance(as_of, str) or as_of == "":
        return None
    field_path = "/coins"
    bound_id = None
    if chosen_id:
        for index, row in enumerate(coins):
            if row["coin_id"] == chosen_id:
                bound_id = chosen_id
                field_path = f"/coins/{index}/id"
                break
    return {
        "title": "resolved via CoinGecko search",
        "query": query.strip(),
        "candidate_count": len(coins),
        "chosen_id": bound_id,
        "as_of": as_of,
        "as_of_text": format_iso_stamp(as_of),
        "endpoint_key": "search",
        "field_path": field_path,
    }

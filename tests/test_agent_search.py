"""Search classification from synthetic bodies. No network."""

from __future__ import annotations

import json
from pathlib import Path

from proofline.agent.results import Ambiguous, Unresolved
from proofline.agent.search import classify_search

_DIR = Path(__file__).resolve().parent / "fixtures" / "synthetic"


def _body(name: str) -> dict[str, object]:
    document = json.loads((_DIR / name).read_text(encoding="utf-8"))
    assert document["label"] == "synthetic"
    body = document["body"]
    assert isinstance(body, dict)
    return body


def test_empty_or_one_coin_is_unresolved() -> None:
    empty = classify_search(_body("search-empty.json"))
    one = classify_search(_body("search-one.json"))
    missing = classify_search({})

    assert isinstance(empty, Unresolved)
    assert isinstance(one, Unresolved)
    assert isinstance(missing, Unresolved)


def test_two_coins_keep_order_and_drop_the_rank() -> None:
    result = classify_search(_body("search-two.json"))

    assert isinstance(result, Ambiguous)
    assert [item.name for item in result.candidates] == ["Alpha", "Beta"]
    assert [item.symbol for item in result.candidates] == ["ALP", "BET"]
    assert [item.coin_id for item in result.candidates] == ["alpha", "beta"]
    assert all(item.solana_mint is None for item in result.candidates)
    dumped = result.model_dump(mode="json")
    assert "424242" not in str(dumped)
    assert "424243" not in str(dumped)
    assert "market_cap_rank" not in str(dumped)

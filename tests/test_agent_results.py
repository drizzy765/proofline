"""Result types and UUIDv7 ids. No fixtures and no network."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from proofline.agent.results import Ambiguous, Blocked, Unresolved, new_id
from proofline.claims.models import Candidate


def test_results_reject_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        Blocked(rule="FW-05", claim_id="c1", detail="value", extra=True)
    with pytest.raises(ValidationError):
        Unresolved(price_usd="1")
    with pytest.raises(ValidationError):
        Ambiguous(
            candidates=[
                Candidate(name="Alpha", symbol="ALP", coin_id="alpha"),
                Candidate(name="Beta", symbol="BET", coin_id="beta"),
            ],
            market_cap_usd="1",
        )


def test_candidate_rejects_a_market_figure_field() -> None:
    with pytest.raises(ValidationError):
        Candidate.model_validate(
            {
                "name": "Alpha",
                "symbol": "ALP",
                "coin_id": "alpha",
                "market_cap_rank": 424242,
            }
        )


def test_new_id_is_a_uuid7() -> None:
    first = new_id()
    second = new_id()

    assert first != second
    assert len(first) == 36
    assert first[14] == "7"
    assert first[19] in "89ab"
    hexed = first.replace("-", "")
    assert len(hexed) == 32
    int(hexed, 16)

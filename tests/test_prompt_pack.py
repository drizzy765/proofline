"""Prompt packing. Synthetic rows only, except a length check on the recorded pools file."""

from __future__ import annotations

from pathlib import Path

from proofline.agent.prompt_pack import pack_body, pack_messages
from proofline.agent.prompts import EvidenceItem, draft_messages
from proofline.canonical import canonical_json, loads
from proofline.coingecko.catalog import resolve_pointer

_RECORDED = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "recorded"


def _pools() -> str:
    body = {
        "data": [
            {
                "id": "pool-a",
                "type": "pool",
                "attributes": {
                    "address": "addr-a",
                    "reserve_in_usd": "1.25",
                    "volume_usd": {"h24": "9.5"},
                    "transactions": {"h24": {"buys": 3}},
                },
            },
            {
                "id": "pool-b",
                "type": "pool",
                "attributes": {
                    "address": "addr-b",
                    "reserve_in_usd": "4.50",
                    "volume_usd": {"h24": "8"},
                },
            },
        ]
    }
    return canonical_json(body).decode("utf-8")


def test_pool_pack_keeps_address_reserve_and_order() -> None:
    packed = pack_body("onchain_token_pools", _pools())
    parsed = loads(packed)
    assert isinstance(parsed, dict)
    rows = parsed["data"]
    assert isinstance(rows, list)
    assert [row["id"] for row in rows] == ["pool-a", "pool-b"]
    assert "volume_usd" not in packed
    assert "transactions" not in packed
    assert resolve_pointer(parsed, "/data/0/attributes/reserve_in_usd") == "1.25"
    assert resolve_pointer(parsed, "/data/1/attributes/address") == "addr-b"
    assert pack_body("onchain_token_pools", packed) == packed


def test_other_endpoints_stay_whole() -> None:
    body = canonical_json({"data": {"attributes": {"price_usd": "2.00"}}}).decode("utf-8")
    assert pack_body("onchain_token", body) == body


def test_recorded_pools_pack_is_short_and_keeps_the_same_pointers() -> None:
    matches = sorted(_RECORDED.glob("*-onchain_token_pools.json"))
    assert len(matches) == 1
    document = loads(matches[0].read_text(encoding="utf-8"))
    assert isinstance(document, dict)
    original = canonical_json(document["body"]).decode("utf-8")
    packed = pack_body("onchain_token_pools", original)
    assert len(original) > 30000
    assert len(packed) < 4000
    assert "volume_usd" not in packed
    full = loads(original)
    slim = loads(packed)
    for pointer in (
        "/data/0/attributes/reserve_in_usd",
        "/data/0/attributes/address",
        "/data/1/attributes/reserve_in_usd",
        "/data/1/attributes/address",
    ):
        assert resolve_pointer(slim, pointer) == resolve_pointer(full, pointer)


def test_draft_envelope_drops_the_extra_pool_fields() -> None:
    messages = draft_messages([EvidenceItem("receipt-a", "onchain_token_pools", _pools())])
    packed = pack_messages(messages)
    user = packed[1]["content"]
    assert "receipt-a" in user
    assert "reserve_in_usd" in user
    assert "volume_usd" not in user
    assert pack_messages(packed) == packed

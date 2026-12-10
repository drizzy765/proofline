"""Shrink the pools text the model sees. Stored receipts stay whole.

``onchain_token_pools`` keeps every row, in order, with ``id``, ``type``,
``attributes.address``, and ``attributes.reserve_in_usd``. Other endpoint
keys are returned unchanged. Packing twice is the same as packing once.
"""

from __future__ import annotations

import re

from proofline.canonical import CanonicalError, canonical_json, loads

_BLOCK = re.compile(r'(<receipt id="[^"]*" endpoint="([^"]*)">\n)([^\n]*)(\n</receipt>)')
_POOLS = "onchain_token_pools"


def pack_body(endpoint_key: str, body_json: str) -> str:
    """Return the prompt body for one receipt. Non-pool endpoints are unchanged."""
    if endpoint_key != _POOLS:
        return body_json
    try:
        parsed = loads(body_json)
    except CanonicalError:
        return body_json
    if not isinstance(parsed, dict):
        return body_json
    data = parsed.get("data")
    if not isinstance(data, list):
        return body_json
    packed = {"data": [_row(row) for row in data]}
    return canonical_json(packed).decode("utf-8")


def pack_messages(messages: list[dict[str, str]]) -> list[dict[str, str]]:
    """Pack receipt bodies inside user messages. System text is left as it is."""
    packed: list[dict[str, str]] = []
    for message in messages:
        content = message["content"]
        if message["role"] == "user":
            content = _BLOCK.sub(_replace_block, content)
        packed.append({"role": message["role"], "content": content})
    return packed


def _replace_block(match: re.Match[str]) -> str:
    endpoint_key = match.group(2)
    body = pack_body(endpoint_key, match.group(3))
    return match.group(1) + body + match.group(4)


def _row(row: object) -> object:
    if not isinstance(row, dict):
        return row
    packed: dict[str, object] = {}
    if "id" in row:
        packed["id"] = row["id"]
    if "type" in row:
        packed["type"] = row["type"]
    attributes = row.get("attributes")
    if isinstance(attributes, dict):
        kept: dict[str, object] = {}
        if "address" in attributes:
            kept["address"] = attributes["address"]
        if "reserve_in_usd" in attributes:
            kept["reserve_in_usd"] = attributes["reserve_in_usd"]
        if kept:
            packed["attributes"] = kept
    return packed

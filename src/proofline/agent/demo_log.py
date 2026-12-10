"""Write one demo-pair log line and check it for secrets and unbound decimals.

The writer does not call a model or CoinGecko. A log record has no header map
and no secret field. ``unbound_decimals`` ignores a four-digit year.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

_TOKEN = re.compile(r"(?<!\d)(\d+(?:\.\d+)?)(?!\d)")


class DemoLogError(Exception):
    """The log cannot be written or it contains a secret. The message has no secret."""


class _Receipt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    receipt_id: str
    endpoint_key: str


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid")

    system: Literal["proofline", "baseline"]
    model: str
    started_at: str
    receipts: list[_Receipt]
    outcome: Literal["memo", "blocked"] | None = None
    rule: str | None = None
    attempts: int | None = None
    text: str | None = None


def write_log(path: Path, record: Mapping[str, object]) -> None:
    """Append one JSON object. Raises ``DemoLogError`` when the record is not a log line."""
    try:
        parsed = _Record.model_validate(dict(record))
    except ValidationError:
        raise DemoLogError("log record is not valid") from None
    line = json.dumps(parsed.model_dump(mode="json", exclude_none=True), sort_keys=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def assert_no_secret(path: Path, secrets: list[str]) -> None:
    """Raise ``DemoLogError`` when any non-empty secret appears in the file."""
    text = path.read_text(encoding="utf-8")
    for secret in secrets:
        if secret != "" and secret in text:
            raise DemoLogError("log contains a secret")


def decimal_tokens(text: str) -> list[str]:
    """Return decimal tokens in ``text``. A four-digit year is omitted.

    The same token is returned once, in order. ``1.50`` and ``1.5`` stay
    distinct strings; callers that compare values use ``Decimal``.
    """
    found: list[str] = []
    seen: set[str] = set()
    for token in _tokens(text):
        if token in seen:
            continue
        seen.add(token)
        found.append(token)
    return found


def unbound_decimals(text: str, excerpt_values: AbstractSet[str]) -> list[str]:
    """Return decimal tokens in ``text`` that are not excerpt values.

    A four-digit year from 1900 through 2100 is not a hit. Equal decimals
    match, so ``1.50`` and ``1.5`` are the same value.
    """
    known = _decimals(excerpt_values)
    found: list[str] = []
    seen: set[str] = set()
    for token in _tokens(text):
        try:
            number = Decimal(token)
        except InvalidOperation:
            continue
        if number in known or token in seen:
            continue
        seen.add(token)
        found.append(token)
    return found


def _tokens(text: str) -> list[str]:
    tokens: list[str] = []
    for match in _TOKEN.finditer(text):
        token = match.group(1)
        if _is_year(token):
            continue
        try:
            Decimal(token)
        except InvalidOperation:
            continue
        tokens.append(token)
    return tokens


def _decimals(values: AbstractSet[str]) -> set[Decimal]:
    known: set[Decimal] = set()
    for value in values:
        try:
            known.add(Decimal(value))
        except InvalidOperation:
            continue
    return known


def _is_year(token: str) -> bool:
    if "." in token or len(token) != 4:
        return False
    year = int(token)
    return 1900 <= year <= 2100

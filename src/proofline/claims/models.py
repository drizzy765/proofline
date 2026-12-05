"""Memo, claim, and entity models for ``proofline.memo/v1``.

The model rejects unknown fields, duplicate claim ids, a line that carries both
a claim and an entity, and any claim on an ``ambiguous`` or ``unresolved`` memo.
Line order and the firewall rules are checked separately.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from proofline.ledger.models import Subject

_SCHEMA = "proofline.memo/v1"
_DECIMAL = re.compile(r"^-?(?:0|[1-9]\d*)(?:\.\d+)?$")

LINE_IDS: tuple[str, ...] = (
    "price_usd",
    "market_cap_usd",
    "fdv_usd",
    "pool_liquidity_usd",
    "top_holder_concentration",
    "security_flag",
)
LINE_CLAIM_METRIC: dict[str, str] = {
    "price_usd": "price_usd",
    "market_cap_usd": "market_cap_usd",
    "fdv_usd": "fdv_usd",
    "pool_liquidity_usd": "pool_liquidity_usd",
    "top_holder_concentration": "top_n_share_pct",
}
UNAVAILABLE_TEXT = "not available from CoinGecko"


class ClaimError(Exception):
    """A memo or claim cannot be built."""


class ReceiptBinding(BaseModel):
    """A claim or entity taken from one field of one receipt."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["receipt"]
    receipt_id: str
    field_path: str


class CalcBinding(BaseModel):
    """A claim produced by a whitelisted calculator."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["calc"]
    fn: str
    fn_version: str
    inputs: list[str]
    roles: list[str]
    n: int | None = None

    @model_validator(mode="after")
    def _inputs_match_roles(self) -> CalcBinding:
        if len(self.inputs) != len(self.roles):
            raise ValueError("calc inputs and roles differ in length")
        return self


class Claim(BaseModel):
    """One numeric statement. ``value`` is a decimal string."""

    model_config = ConfigDict(extra="forbid")

    claim_id: str
    metric: str
    value: str
    unit: str
    subject: Subject
    as_of: str
    binding: ReceiptBinding | CalcBinding

    @model_validator(mode="after")
    def _value_is_decimal(self) -> Claim:
        if _DECIMAL.fullmatch(self.value) is None:
            raise ValueError("value must be a decimal string")
        return self


class Entity(BaseModel):
    """A non-numeric bound value, such as one security flag."""

    model_config = ConfigDict(extra="forbid")

    entity_id: str
    name: str
    subject: Subject
    binding: ReceiptBinding


class MemoLine(BaseModel):
    """One fixed memo line. A bound line cites a claim or an entity, not both."""

    model_config = ConfigDict(extra="forbid")

    line_id: str
    status: Literal["bound", "unavailable"]
    claim_id: str | None = None
    entity_id: str | None = None

    @model_validator(mode="after")
    def _one_target(self) -> MemoLine:
        if self.claim_id is not None and self.entity_id is not None:
            raise ValueError("line has both claim_id and entity_id")
        if self.status == "bound" and self.claim_id is None and self.entity_id is None:
            raise ValueError("bound line has no target")
        if self.status == "unavailable" and (self.claim_id is not None or self.entity_id is not None):
            raise ValueError("unavailable line has a target")
        return self


class UnavailableLine(BaseModel):
    """The sentence shown for a line with no source field."""

    model_config = ConfigDict(extra="forbid")

    line_id: str
    text: str


class Candidate(BaseModel):
    """One search row. Shown only when resolution is ambiguous."""

    model_config = ConfigDict(extra="forbid")

    name: str
    symbol: str
    coin_id: str | None = None
    solana_mint: str | None = None


class Resolution(BaseModel):
    """How the mint or ticker was chosen."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["mint_given", "resolved", "ambiguous", "unresolved"]
    search_receipt_id: str | None = None
    candidates: list[Candidate] = Field(default_factory=list)


class MemoInput(BaseModel):
    """The string the caller pasted, and which kind they claimed it was."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["solana_mint", "ticker"]
    raw: str


class ModelInfo(BaseModel):
    """The model that produced the memo, or ``hand-built`` for a fixture memo."""

    model_config = ConfigDict(extra="forbid")

    name: str
    provider: str


class Memo(BaseModel):
    """A due-diligence memo. Display text is not stored on the memo."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    schema_version: Literal["proofline.memo/v1"] = Field(default=_SCHEMA, alias="schema")
    report_id: str
    run_id: str
    created_at: str
    input: MemoInput
    resolution: Resolution
    subject: Subject | None
    model: ModelInfo
    lines: list[MemoLine]
    claims: list[Claim]
    entities: list[Entity] = Field(default_factory=list)
    unavailable: list[UnavailableLine] = Field(default_factory=list)

    @model_validator(mode="after")
    def _schema_rules(self) -> Memo:
        claim_ids = [claim.claim_id for claim in self.claims]
        if len(claim_ids) != len(set(claim_ids)):
            raise ValueError("duplicate claim_id")
        entity_ids = [entity.entity_id for entity in self.entities]
        if len(entity_ids) != len(set(entity_ids)):
            raise ValueError("duplicate entity_id")
        open_resolution = self.resolution.status in {"ambiguous", "unresolved"}
        has_figures = bool(self.lines or self.claims or self.entities or self.unavailable)
        if open_resolution and (has_figures or self.subject is not None):
            raise ValueError("ambiguous and unresolved memos have no claims")
        return self

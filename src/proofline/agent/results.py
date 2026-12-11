"""Results of a memo run that are not a memo, plus run ids.

``Blocked``, ``Ambiguous``, and ``Unresolved`` are the three stops in
``docs/SPEC.md``. None of them is ``VERIFIED``. ``new_id`` returns a UUIDv7
string and does not add a dependency.
"""

from __future__ import annotations

import os
import time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from proofline.claims.models import Candidate


class Blocked(BaseModel):
    """The firewall rejected the draft after the last attempt."""

    model_config = ConfigDict(extra="forbid")

    blocked: Literal[True] = True
    rule: str
    claim_id: str | None = None
    detail: str
    claim_value: str | None = None
    receipt_value: str | None = None


class Ambiguous(BaseModel):
    """More than one search coin. No claims and no market figures."""

    model_config = ConfigDict(extra="forbid")

    ambiguous: Literal[True] = True
    candidates: list[Candidate] = Field(min_length=2)


class Unresolved(BaseModel):
    """The ticker did not yield a Solana mint. No claims."""

    model_config = ConfigDict(extra="forbid")

    unresolved: Literal[True] = True


def new_id() -> str:
    """Return one UUIDv7 string. Two calls differ."""
    raw = bytearray(os.urandom(16))
    unix_ms = int(time.time() * 1000)
    raw[0:6] = unix_ms.to_bytes(6, "big")
    raw[6] = (raw[6] & 0x0F) | 0x70
    raw[8] = (raw[8] & 0x3F) | 0x80
    hexed = raw.hex()
    return f"{hexed[0:8]}-{hexed[8:12]}-{hexed[12:16]}-{hexed[16:20]}-{hexed[20:32]}"

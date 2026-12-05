"""Structural firewall rules FW-01, FW-02, FW-11, FW-13, FW-15.

FW-14 is a schema failure reported by the engine before these rules run.
"""

from __future__ import annotations

from collections import defaultdict

from pydantic import BaseModel, ConfigDict, Field

from proofline.claims.models import LINE_CLAIM_METRIC, LINE_IDS, UNAVAILABLE_TEXT, Memo
from proofline.claims.render import RenderError, display, format_value, template
from proofline.firewall.scanner import find_numeric_tokens


class Violation(BaseModel):
    """One firewall failure. ``claim_id`` is null for memo-level rules."""

    model_config = ConfigDict(extra="forbid")

    rule: str
    claim_id: str | None = None
    detail: str


class FirewallResult(BaseModel):
    """``ok`` is true only when ``violations`` is empty. Warnings do not fail the memo."""

    model_config = ConfigDict(extra="forbid")

    ok: bool
    violations: list[Violation]
    warnings: list[str] = Field(default_factory=list)


def violation(rule: str, claim_id: str | None, detail: str) -> Violation:
    """Build one violation."""
    return Violation(rule=rule, claim_id=claim_id, detail=detail)


def duplicate_values(values: list[str], claim_id: str) -> list[Violation]:
    """FW-02 when one claim is shown as two different strings."""
    if len(values) > 1 and len(set(values)) > 1:
        return [
            violation(rule="FW-02", claim_id=claim_id, detail="claim rendered twice with different values")
        ]
    return []


def structural(memo: Memo, rendered: str | None) -> tuple[list[Violation], list[str]]:
    """Run the rules that do not read receipt bodies."""
    violations: list[Violation] = []
    violations.extend(line_violations(memo))
    violations.extend(unavailable_violations(memo))
    text = template(memo)
    if find_numeric_tokens(text):
        violations.append(violation("FW-01", None, "template contains a number"))
    violations.extend(placeholder_violations(memo, text))
    fresh: str | None
    try:
        fresh = display(memo)
    except RenderError:
        fresh = None
        violations.append(violation("FW-02", None, "placeholder does not resolve"))
    if rendered is not None and fresh is not None and rendered != fresh:
        violations.append(violation("FW-13", None, "display text was not rendered by the system"))
    return violations, unused_claim_warnings(memo)


def line_violations(memo: Memo) -> list[Violation]:
    """FW-15. The six line ids, in order, each bound to the metric for that line."""
    if [line.line_id for line in memo.lines] != list(LINE_IDS):
        return [violation("FW-15", None, "lines are not the fixed six")]
    claims = {claim.claim_id: claim for claim in memo.claims}
    entities = {entity.entity_id: entity for entity in memo.entities}
    violations: list[Violation] = []
    for line in memo.lines:
        if line.status == "unavailable":
            continue
        if line.line_id == "security_flag":
            entity = entities.get(line.entity_id or "")
            claim = claims.get(line.claim_id or "")
            entity_ok = line.entity_id is not None and entity is not None and line.claim_id is None
            claim_ok = claim is not None and claim.metric == "is_honeypot"
            if not entity_ok and not claim_ok:
                violations.append(violation("FW-15", line.claim_id, "security line is not one flag"))
            continue
        claim = claims.get(line.claim_id or "")
        expected = LINE_CLAIM_METRIC[line.line_id]
        if claim is None or claim.metric != expected:
            violations.append(violation("FW-15", line.claim_id, "bound line metric does not match"))
    return violations


def unavailable_violations(memo: Memo) -> list[Violation]:
    """FW-11. The sentence is exact, and an unavailable line has no claim."""
    violations: list[Violation] = []
    for row in memo.unavailable:
        if row.text != UNAVAILABLE_TEXT:
            violations.append(violation("FW-11", None, "unavailable sentence was changed"))
    for line in memo.lines:
        if line.status != "unavailable":
            continue
        texts = [row.text for row in memo.unavailable if row.line_id == line.line_id]
        if texts != [UNAVAILABLE_TEXT]:
            violations.append(violation("FW-11", None, "unavailable line has the wrong sentence"))
        metric = LINE_CLAIM_METRIC.get(line.line_id)
        if metric is not None and any(claim.metric == metric for claim in memo.claims):
            violations.append(violation("FW-11", None, "unavailable line still has a claim"))
    return violations


def placeholder_violations(memo: Memo, text: str) -> list[Violation]:
    """FW-02 for missing targets and for one claim shown twice with two values."""
    import re

    violations: list[Violation] = []
    claim_ids = {claim.claim_id: claim for claim in memo.claims}
    entity_ids = {entity.entity_id for entity in memo.entities}
    shown: dict[str, list[str]] = defaultdict(list)
    for claim_id in re.findall(r"\{\{claim:([A-Za-z0-9_]+)\}\}", text):
        claim = claim_ids.get(claim_id)
        if claim is None:
            violations.append(violation("FW-02", claim_id, "claim placeholder is missing"))
            continue
        shown[claim_id].append(format_value(claim.value, claim.unit))
    for entity_id in re.findall(r"\{\{entity:([A-Za-z0-9_]+)\}\}", text):
        if entity_id not in entity_ids:
            violations.append(violation("FW-02", None, "entity placeholder is missing"))
    for claim_id, values in shown.items():
        violations.extend(duplicate_values(values, claim_id))
    return violations


def unused_claim_warnings(memo: Memo) -> list[str]:
    """Claim ids that no line renders. These are warnings, not violations."""
    used = {line.claim_id for line in memo.lines if line.claim_id is not None}
    return [claim.claim_id for claim in memo.claims if claim.claim_id not in used]

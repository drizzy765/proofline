"""Grounding rate and completion count from raw logs only."""

from __future__ import annotations

import json
from pathlib import Path


def from_run_dir(run_dir: Path) -> dict[str, object]:
    """Recompute counts from ``cases.jsonl``. Does not invent percentages."""
    path = run_dir / "cases.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    proofline = [row for row in rows if row.get("system") == "proofline"]
    baseline = [row for row in rows if row.get("system") == "baseline"]
    allowed = [row for row in proofline if row.get("verdict") == "memo"]
    blocked = [row for row in proofline if row.get("verdict") == "blocked"]
    return {
        "proofline_cases": len(proofline),
        "baseline_cases": len(baseline),
        "proofline_allowed": len(allowed),
        "proofline_blocked": len(blocked),
        "blocked_rules": [row.get("rule") for row in blocked if row.get("rule")],
        "tamper_status": next(
            (row.get("verdict") for row in rows if row.get("case_id") == "TMP-digit"),
            None,
        ),
    }

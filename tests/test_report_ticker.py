"""A ticker with two search coins stops. No market figures."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from proofline.config import load_settings
from proofline.report_run import run_report

_ROOT = Path(__file__).resolve().parents[1]
_TWO = _ROOT / "tests" / "fixtures" / "synthetic" / "search-two.json"
FAKE_KEY = "test-key-not-real"
NOW = datetime(2026, 12, 5, 13, 24, 50, tzinfo=UTC)


class _Scripted:
    def send(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        query: dict[str, str],
    ) -> tuple[int, bytes]:
        body = json.loads(_TWO.read_text(encoding="utf-8"))["body"]
        return 200, json.dumps(body).encode("utf-8")


def test_two_search_coins_are_ambiguous(tmp_path) -> None:
    outcome = run_report(
        "ALP",
        kind="ticker",
        replay=False,
        out=None,
        do_anchor=False,
        transport=_Scripted(),
        settings=load_settings(
            _env_file=None, coingecko_api_key=FAKE_KEY, coingecko_plan="analyst"
        ),
        now=NOW,
        bundles_dir=tmp_path,
    )
    assert outcome.kind == "ambiguous"
    assert outcome.memo is None
    assert outcome.candidates is not None
    assert len(outcome.candidates) == 2
    assert {row.symbol for row in outcome.candidates} == {"ALP", "BET"}
    assert all(row.solana_mint is None for row in outcome.candidates)
    assert list(tmp_path.glob("*.json")) == []
    assert FAKE_KEY not in str(outcome)

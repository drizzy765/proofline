"""Demo-pair log writer. Decimals here are synthetic, not recorded claims."""

from __future__ import annotations

from pathlib import Path

import pytest

from proofline.agent.demo_log import (
    DemoLogError,
    assert_no_secret,
    decimal_tokens,
    unbound_decimals,
    write_log,
)


def test_a_secret_in_the_log_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "demo.jsonl"
    write_log(
        path,
        {
            "system": "baseline",
            "model": "scripted-model",
            "started_at": "2026-12-10T00:00:00Z",
            "text": "volume is 9.5",
            "receipts": [{"receipt_id": "r1", "endpoint_key": "search"}],
        },
    )
    path.write_text(path.read_text(encoding="utf-8") + "test-key-not-real\n", encoding="utf-8")
    with pytest.raises(DemoLogError):
        assert_no_secret(path, ["test-key-not-real", "bearer-token-not-real"])


def test_excerpt_decimals_and_a_year_are_not_unbound() -> None:
    assert unbound_decimals("price 1.25 in 2026", {"1.25"}) == []


def test_an_extra_synthetic_decimal_is_unbound() -> None:
    assert unbound_decimals("volume is 9.5", {"1.25"}) == ["9.5"]


def test_decimal_tokens_skip_a_synthetic_year() -> None:
    assert decimal_tokens("volume 9.5 in 2026") == ["9.5"]

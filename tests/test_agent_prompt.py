"""Fixed-memo prompt. Uses a one-field envelope, not a recorded body."""

from __future__ import annotations

from proofline.agent.prompts import (
    EvidenceItem,
    baseline_messages,
    draft_messages,
    retry_message,
    system_prompt,
)
from proofline.claims.models import LINE_IDS
from proofline.firewall.rules import Violation


def test_system_prompt_lists_the_six_lines_in_order() -> None:
    text = system_prompt()
    position = -1
    for line_id in LINE_IDS:
        found = text.find(line_id)
        assert found > position
        position = found
    assert "liquidity_to_mcap" not in text
    assert "display text" in text


def test_prompt_drops_a_supplied_key() -> None:
    secret = "test-key-not-real"
    messages = draft_messages(
        [
            EvidenceItem(
                receipt_id="receipt-a",
                endpoint_key="search",
                body_json='{"note":"test-key-not-real"}',
            )
        ],
        secret=secret,
    )

    dumped = str(messages)
    assert secret not in dumped
    assert "receipt-a" in dumped
    assert "search" in dumped


def test_baseline_prompt_asks_for_volume_and_drops_the_key() -> None:
    secret = "test-key-not-real"
    messages = baseline_messages(
        [
            EvidenceItem(
                receipt_id="receipt-a",
                endpoint_key="search",
                body_json='{"note":"test-key-not-real"}',
            )
        ],
        secret=secret,
    )
    dumped = str(messages)
    assert secret not in dumped
    assert "receipt-a" in dumped
    assert "24h volume" in dumped
    assert "FW-" not in dumped
    assert "invent" not in dumped.lower()


def test_retry_quotes_the_rule_and_not_the_value() -> None:
    value = "123.45"
    text = retry_message(
        [Violation(rule="FW-05", claim_id="c1", detail=value)],
        secret="",
    )

    assert "FW-05" in text
    assert "c1" in text
    assert value not in text

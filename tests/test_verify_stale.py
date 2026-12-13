"""Stale and failure read-backs. A cached read is UNVERIFIED_STALE, never VERIFIED."""

from __future__ import annotations

import json
from pathlib import Path

from proofline.bundle import anchor_from_recorded_tx, attach_anchor
from proofline.solana import messages
from proofline.solana.rpc import RpcError
from proofline.verifier.verify import EXIT_CODES, failure_message, verify

_ROOT = Path(__file__).resolve().parents[1]
_BUNDLE = _ROOT / "tests" / "fixtures" / "solana" / "devnet-bundle.json"
_TX = _ROOT / "tests" / "fixtures" / "solana" / "devnet-memo-tx.json"


class _Value:
    def __init__(self, result: object) -> None:
        self._result = result

    def call(self, method: str, params: list[object]) -> object:
        if isinstance(self._result, Exception):
            raise self._result
        if method != "getTransaction":
            raise RpcError("rpc request failed")
        return self._result


def _load() -> tuple[dict, dict]:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    tx = json.loads(_TX.read_text(encoding="utf-8"))
    if "anchor" not in document:
        document = attach_anchor(document, anchor_from_recorded_tx(tx))
    return document, tx


def test_verified_then_failure_is_stale_and_never_verified() -> None:
    document, tx = _load()
    first = verify(document, _Value(tx["transaction"]), allowed_signers={tx["signer"]})
    assert first.status == "VERIFIED"
    assert first.readback is not None
    assert first.readback.read_at
    second = verify(document, _Value(RpcError("down")), allowed_signers={tx["signer"]})
    assert second.status == "UNVERIFIED_STALE"
    assert second.status != "VERIFIED"
    assert second.readback is not None
    message = failure_message(second)
    assert message == messages.stale_sentence(second.readback.read_at or "")
    assert "matched the memo we read at" in (message or "")


def test_rpc_failure_without_cache_is_human_sentence() -> None:
    document, tx = _load()
    result = verify(document, _Value(RpcError("down")), allowed_signers={tx["signer"]})
    assert result.status == "UNVERIFIED"
    message = failure_message(result) or ""
    assert message == messages.COULD_NOT_REACH
    assert "Retrying" not in message
    assert "unreachable" not in message
    assert "not read back" not in message


def test_memo_absent_without_cache_is_honest_not_retrying() -> None:
    document, tx = _load()
    result = verify(document, _Value(None), allowed_signers={tx["signer"]})
    assert result.status == "UNVERIFIED"
    message = failure_message(result) or ""
    assert message == messages.COULD_NOT_REACH
    assert "Retrying" not in message
    assert "not read back" not in message


def test_verified_has_no_failure_message() -> None:
    document, tx = _load()
    result = verify(document, _Value(tx["transaction"]), allowed_signers={tx["signer"]})
    assert result.status == "VERIFIED"
    assert failure_message(result) is None


def test_stale_exit_code_is_two() -> None:
    assert EXIT_CODES["UNVERIFIED_STALE"] == 2


def test_format_block_time_is_human_and_relative() -> None:
    from datetime import UTC, datetime

    from proofline.solana.messages import format_block_time

    now = datetime(2026, 12, 12, 16, 0, tzinfo=UTC)
    epoch = int(datetime(2026, 12, 6, 14, 31, tzinfo=UTC).timestamp())
    text = format_block_time(epoch, now)
    assert text.startswith("6 Dec 2026, 14:31 UTC")
    assert "ago" in text
    assert str(epoch) not in text


def test_display_title_collapses_a_duplicate() -> None:
    from proofline.api.recorded import display_title

    assert display_title("SLERF", "SLERF") == "SLERF"
    assert display_title("Bonk", "BONK") == "Bonk · BONK"
    assert display_title("dogwifhat", "WIF") == "dogwifhat · WIF"
    assert display_title(None, "X") is None

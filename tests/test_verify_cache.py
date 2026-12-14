"""The web check may serve a labelled 120 s read; the CLI never does."""

from __future__ import annotations

import json
from pathlib import Path

from proofline.solana import readback_cache
from proofline.solana.rpc import RpcError
from proofline.verifier.verify import verify

_ROOT = Path(__file__).resolve().parents[1]
_BUNDLE = _ROOT / "examples" / "bundles" / "bonk-2026-12-05.json"
_TX = _ROOT / "tests" / "fixtures" / "solana" / "mainnet-memo-tx.json"


class _Counting:
    def __init__(self, result: object) -> None:
        self._result = result
        self.calls = 0

    def call(self, method: str, params: list[object]) -> object:
        if method != "getTransaction":
            raise RpcError("rpc request failed")
        self.calls += 1
        return self._result


def _load() -> tuple[dict, dict]:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    tx = json.loads(_TX.read_text(encoding="utf-8"))
    return document, tx


def test_web_check_second_call_uses_the_cache() -> None:
    document, tx = _load()
    rpc = _Counting(tx["transaction"])
    first = verify(
        document,
        rpc,
        allowed_signers={tx["signer"]},
        cache_ttl_s=120,
    )
    assert first.status == "VERIFIED"
    assert first.readback is not None
    assert first.readback.cached is False
    second = verify(
        document,
        rpc,
        allowed_signers={tx["signer"]},
        cache_ttl_s=120,
    )
    assert second.status == "VERIFIED"
    assert second.readback is not None
    assert second.readback.cached is True
    assert isinstance(second.readback.age_seconds, int)
    assert rpc.calls == 1


def test_cli_verify_never_uses_the_cache() -> None:
    document, tx = _load()
    rpc = _Counting(tx["transaction"])
    verify(document, rpc, allowed_signers={tx["signer"]})
    verify(document, rpc, allowed_signers={tx["signer"]})
    assert rpc.calls == 2


def test_cache_expiry_is_120s() -> None:
    readback_cache.remember(
        "sig",
        readback_cache.CachedRead(
            signature="sig",
            slot=1,
            block_time=None,
            commitment="finalized",
            endpoint="helius",
            read_at="13 Dec 2026, 17:05 UTC",
            memo="memo",
            signer="signer",
            read_epoch=100.0,
        ),
    )
    assert readback_cache.recall_fresh("sig", 120, now=219.9) is not None
    assert readback_cache.recall_fresh("sig", 120, now=220.1) is None

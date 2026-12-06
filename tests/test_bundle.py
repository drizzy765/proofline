"""Bundle hash excludes the anchor and changes when a cited value changes."""

from __future__ import annotations

import json
from pathlib import Path

from proofline.bundle import (
    anchor_from_recorded_tx,
    attach_anchor,
    bundle_document,
    bundle_hash,
)
from proofline.claims.assemble import assemble_recorded_memo
from proofline.coingecko.catalog import load_catalog
from proofline.ledger.store import Ledger

_MINT = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
_ROOT = Path(__file__).resolve().parents[1]
_ROOT_RECORDED = _ROOT / "tests" / "fixtures" / "recorded"
_DEVNET_BUNDLE = _ROOT / "tests" / "fixtures" / "solana" / "devnet-bundle.json"
_DEVNET_TX = _ROOT / "tests" / "fixtures" / "solana" / "devnet-memo-tx.json"


def test_anchor_field_does_not_change_the_bundle_hash(tmp_path) -> None:
    document = _document(tmp_path)
    stored = document["bundle_hash"]
    document["anchor"] = {"cluster": "devnet", "signature": "sig", "slot": 1, "signer": "signer"}
    assert bundle_hash(document) == stored


def test_recorded_preimage_matches_the_stored_hash() -> None:
    document = json.loads(_DEVNET_BUNDLE.read_text(encoding="utf-8"))
    tx = json.loads(_DEVNET_TX.read_text(encoding="utf-8"))
    bare = {key: value for key, value in document.items() if key != "anchor"}
    assert "anchor" not in bare
    assert bare["bundle_hash"] == tx["bundle_hash"]
    assert bundle_hash(bare) == bare["bundle_hash"]


def test_recorded_anchor_leaves_the_bundle_hash_unchanged() -> None:
    document = json.loads(_DEVNET_BUNDLE.read_text(encoding="utf-8"))
    tx = json.loads(_DEVNET_TX.read_text(encoding="utf-8"))
    bare = {key: value for key, value in document.items() if key != "anchor"}
    anchor = anchor_from_recorded_tx(tx)
    attached = attach_anchor(bare, anchor)
    assert attached["bundle_hash"] == bare["bundle_hash"]
    assert bundle_hash(attached) == bare["bundle_hash"]
    assert attached["anchor"]["signature"] == tx["signature"]
    assert attached["anchor"]["signer"] == tx["signer"]
    assert attached["anchor"]["cluster"] == tx["cluster"]


def test_changing_an_excerpt_changes_the_bundle_hash(tmp_path) -> None:
    document = _document(tmp_path)
    before = document["bundle_hash"]
    receipts = document["receipts"]
    assert isinstance(receipts, list)
    excerpts = receipts[1]["excerpts"]
    assert isinstance(excerpts, list) and excerpts
    excerpts[0]["value"] = excerpts[0]["value"] + "9"
    assert bundle_hash(document) != before


def _document(tmp_path):
    ledger = Ledger(tmp_path / "ledger.sqlite")
    assembled = assemble_recorded_memo(
        _ROOT_RECORDED,
        ledger,
        load_catalog(),
        mint=_MINT,
        run_id="bundle-hash",
    )
    return bundle_document(
        assembled.memo,
        ledger.list_run(assembled.memo.run_id),
        catalog_bytes=b"catalog",
        tolerances_bytes=b"tolerances",
        git_commit="test",
    )

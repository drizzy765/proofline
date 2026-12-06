"""Bundle hash excludes the anchor and changes when a cited value changes."""

from __future__ import annotations

from proofline.bundle import bundle_document, bundle_hash
from proofline.claims.assemble import assemble_recorded_memo
from proofline.coingecko.catalog import load_catalog
from proofline.ledger.store import Ledger

_MINT = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
_ROOT_RECORDED = __import__("pathlib").Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "recorded"


def test_anchor_field_does_not_change_the_bundle_hash(tmp_path) -> None:
    document = _document(tmp_path)
    stored = document["bundle_hash"]
    document["anchor"] = {"cluster": "devnet", "signature": "sig", "slot": 1, "signer": "signer"}
    assert bundle_hash(document) == stored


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

"""Proof rows from saved bundle files. No Solana call and no claim values."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from proofline.api.proof_page import UnknownClusterError, proof_rows

_ROOT = Path(__file__).resolve().parents[1]
_BUNDLE = _ROOT / "examples" / "bundles" / "bonk-2026-12-05.json"


def test_hand_built_row_matches_the_bundle_file() -> None:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    rows = proof_rows(_BUNDLE.parent)
    assert len(rows) >= 1
    row = next(item for item in rows if item.report_id == document["bundle_id"])
    assert row.report_id == document["bundle_id"]
    assert row.subject_id == document["report"]["subject"]["id"]
    assert row.bundle_hash == document["bundle_hash"]
    assert row.signature == document["anchor"]["signature"]
    assert row.cluster == document["anchor"]["cluster"]
    assert row.explorer_url == f"https://solscan.io/tx/{row.signature}"
    assert "cluster=" not in row.explorer_url
    assert row.verify_command == (
        "proofline verify examples/bundles/bonk-2026-12-05.json --cluster mainnet-beta"
    )


def test_unanchored_file_is_skipped_and_devnet_uses_the_query(tmp_path: Path) -> None:
    _write(tmp_path / "bare.json", anchor=None)
    _write(
        tmp_path / "dev.json",
        anchor={"cluster": "devnet", "signature": "devsig"},
        bundle_id="dev-sample",
    )
    rows = proof_rows(tmp_path)
    assert len(rows) == 1
    assert rows[0].report_id == "dev-sample"
    assert rows[0].explorer_url == "https://explorer.solana.com/tx/devsig?cluster=devnet"
    assert rows[0].verify_command == ("proofline verify examples/bundles/dev.json --cluster devnet")


def test_unknown_cluster_raises(tmp_path: Path) -> None:
    _write(tmp_path / "other.json", anchor={"cluster": "testnet", "signature": "sig"})
    with pytest.raises(UnknownClusterError):
        proof_rows(tmp_path)


def _write(path: Path, *, anchor: dict[str, str] | None, bundle_id: str = "sample") -> None:
    document: dict[str, object] = {
        "bundle_id": bundle_id,
        "bundle_hash": "ab" * 32,
        "report": {"subject": {"type": "solana_mint", "id": "mint"}},
    }
    if anchor is not None:
        document["anchor"] = anchor
    path.write_text(json.dumps(document), encoding="utf-8")

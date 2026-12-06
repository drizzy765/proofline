"""Anchor the hand-built Bonk bundle hash on devnet.

Reads ANCHOR_KEYPAIR_PATH from the environment. Does not load the CoinGecko
key and does not print the keypair. Stdout is the signature, the slot, the
fee, and the explorer URL.

    .\\.venv\\Scripts\\python.exe scripts\\anchor_devnet.py
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from decimal import Decimal
from pathlib import Path

from proofline.bundle import bundle_document, file_bytes
from proofline.claims.assemble import assemble_recorded_memo
from proofline.coingecko.catalog import load_catalog
from proofline.firewall.engine import check
from proofline.ledger.store import Ledger
from proofline.solana.anchor import DEVNET_RPC, anchor, wait_for_memo
from proofline.solana.keys import load_keypair, public_key
from proofline.solana.rpc import HttpxRpc
from proofline.verifier.anchor_status import classify_readback
from proofline.verifier.tolerances import load_tolerances

_ROOT = Path(__file__).resolve().parents[1]
_MINT = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
_RECORDED = _ROOT / "tests" / "fixtures" / "recorded"
_OUT = _ROOT / "tests" / "fixtures" / "solana"


def main() -> int:
    path_text = os.environ.get("ANCHOR_KEYPAIR_PATH", "")
    if path_text == "":
        print("ANCHOR_KEYPAIR_PATH is empty")
        return 1
    keypair = load_keypair(Path(path_text))
    signer = public_key(keypair)
    with tempfile.TemporaryDirectory() as temporary:
        return _run(Path(temporary), keypair, signer)


def _run(temporary: Path, keypair, signer: str) -> int:
    ledger = Ledger(temporary / "ledger.sqlite")
    assembled = assemble_recorded_memo(
        _RECORDED,
        ledger,
        load_catalog(),
        mint=_MINT,
        run_id="devnet-anchor",
    )
    firewall = check(
        assembled.memo,
        ledger,
        load_catalog(),
        load_tolerances(),
        _stamp(assembled.recorded_at),
    )
    if not firewall.ok:
        print("firewall blocked the memo")
        print("rules=" + ",".join(item.rule for item in firewall.violations))
        return 1
    document = bundle_document(
        assembled.memo,
        ledger.list_run(assembled.memo.run_id),
        catalog_bytes=file_bytes(_ROOT / "data" / "field_catalog.yaml"),
        tolerances_bytes=file_bytes(_ROOT / "data" / "tolerances.yaml"),
        git_commit=_git_commit(),
    )
    bundle_hash = str(document["bundle_hash"])
    rpc = HttpxRpc(DEVNET_RPC)
    try:
        sent = anchor(
            bundle_hash,
            firewall_ok=True,
            keypair=keypair,
            rpc=rpc,
            cluster="devnet",
        )
        fetched = wait_for_memo(sent.signature, rpc)
        raw = rpc.call(
            "getTransaction",
            [
                sent.signature,
                {
                    "encoding": "jsonParsed",
                    "commitment": "finalized",
                    "maxSupportedTransactionVersion": 0,
                },
            ],
        )
    finally:
        rpc.close()
    status = classify_readback(sent.memo, signer, {signer}, lambda: fetched)
    _OUT.mkdir(parents=True, exist_ok=True)
    (_OUT / "devnet-bundle.json").write_text(
        json.dumps(document, indent=2) + "\n",
        encoding="utf-8",
    )
    (_OUT / "devnet-memo-tx.json").write_text(
        json.dumps(
            {
                "label": "recorded",
                "cluster": "devnet",
                "signature": sent.signature,
                "memo": sent.memo,
                "bundle_hash": bundle_hash,
                "signer": signer,
                "slot": fetched.slot,
                "block_time": fetched.block_time,
                "fee_lamports": fetched.fee_lamports,
                "transaction": raw,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (_ROOT / "anchor-keys.json").write_text(
        json.dumps({"schema": "proofline.anchor-keys/v1", "keys": [signer]}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"status={status}")
    print(f"signature={sent.signature}")
    print(f"slot={fetched.slot}")
    print(f"signer={signer}")
    if fetched.fee_lamports is None:
        print("fee_lamports=missing")
    else:
        sol = Decimal(fetched.fee_lamports) / Decimal(1_000_000_000)
        print(f"fee_lamports={fetched.fee_lamports}")
        print(f"fee_sol={sol}")
    print(f"explorer=https://explorer.solana.com/tx/{sent.signature}?cluster=devnet")
    return 0 if status == "ok" else 1


def _stamp(value: str):
    from datetime import datetime

    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    return datetime.fromisoformat(text)


def _git_commit() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "--short=12", "HEAD"],
        cwd=_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return "unknown"
    return result.stdout.strip()


if __name__ == "__main__":
    raise SystemExit(main())

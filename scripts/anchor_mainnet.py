"""Anchor the hand-built Bonk bundle hash on mainnet-beta.

One transaction. Reads ANCHOR_KEYPAIR_PATH from the environment. Does not load
the CoinGecko key and does not print the keypair. Refuses to run again once
``examples/bundles/bonk-2026-12-05.json`` exists.

    .\\.venv\\Scripts\\python.exe scripts\\anchor_mainnet.py
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from decimal import Decimal
from pathlib import Path

from proofline.bundle import attach_anchor, bundle_document, bundle_hash, file_bytes
from proofline.claims.assemble import assemble_recorded_memo
from proofline.coingecko.catalog import load_catalog
from proofline.firewall.engine import check
from proofline.ledger.store import Ledger
from proofline.solana.anchor import MAINNET_RPC, anchor, wait_for_memo
from proofline.solana.keys import load_keypair, public_key
from proofline.solana.readback import MemoNotFound
from proofline.solana.rpc import HttpxRpc, RpcError
from proofline.verifier.anchor_status import classify_readback
from proofline.verifier.tolerances import load_tolerances

_ROOT = Path(__file__).resolve().parents[1]
_MINT = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
_RECORDED = _ROOT / "tests" / "fixtures" / "recorded"
_BUNDLE = _ROOT / "examples" / "bundles" / "bonk-2026-12-05.json"
_TX = _ROOT / "tests" / "fixtures" / "solana" / "mainnet-memo-tx.json"


def main() -> int:
    if _BUNDLE.exists() or _TX.exists():
        print("mainnet bundle already recorded")
        return 1
    path_text = os.environ.get("ANCHOR_KEYPAIR_PATH", "")
    if path_text == "":
        print("ANCHOR_KEYPAIR_PATH is empty")
        return 1
    keypair = load_keypair(Path(path_text))
    signer = public_key(keypair)
    allowed = _allowed_signers()
    if signer not in allowed:
        print("signer is not in anchor-keys.json")
        return 1
    with tempfile.TemporaryDirectory() as temporary:
        return _run(Path(temporary), keypair, signer, allowed)


def _run(temporary: Path, keypair, signer: str, allowed: set[str]) -> int:
    ledger = Ledger(temporary / "ledger.sqlite")
    assembled = assemble_recorded_memo(
        _RECORDED,
        ledger,
        load_catalog(),
        mint=_MINT,
        run_id="mainnet-anchor",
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
    bundle_hash_text = str(document["bundle_hash"])
    rpc = HttpxRpc(MAINNET_RPC)
    try:
        sent = anchor(
            bundle_hash_text,
            firewall_ok=True,
            keypair=keypair,
            rpc=rpc,
            cluster="mainnet-beta",
        )
        print(f"signature={sent.signature}")
        fetched = wait_for_memo(sent.signature, rpc, attempts=40, pause_s=2.0)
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
    except (MemoNotFound, RpcError):
        print("readback=pending")
        return 2
    finally:
        rpc.close()
    status = classify_readback(sent.memo, signer, allowed, lambda: fetched)
    if status != "ok":
        print(f"status={status}")
        return 1
    tx_record = {
        "label": "recorded",
        "cluster": "mainnet-beta",
        "signature": sent.signature,
        "memo": sent.memo,
        "bundle_hash": bundle_hash_text,
        "signer": signer,
        "slot": fetched.slot,
        "block_time": fetched.block_time,
        "fee_lamports": fetched.fee_lamports,
        "transaction": raw,
    }
    attached = attach_anchor(
        document,
        {
            "cluster": "mainnet-beta",
            "signature": sent.signature,
            "slot": fetched.slot,
            "block_time": fetched.block_time,
            "signer": signer,
        },
    )
    if bundle_hash(attached) != bundle_hash_text:
        print("bundle hash changed while attaching the anchor")
        return 1
    _BUNDLE.parent.mkdir(parents=True, exist_ok=True)
    _TX.parent.mkdir(parents=True, exist_ok=True)
    _TX.write_text(json.dumps(tx_record, indent=2) + "\n", encoding="utf-8")
    _BUNDLE.write_text(json.dumps(attached, indent=2) + "\n", encoding="utf-8")
    print("status=ok")
    print(f"slot={fetched.slot}")
    print(f"signer={signer}")
    if fetched.fee_lamports is None:
        print("fee_lamports=missing")
    else:
        sol = Decimal(fetched.fee_lamports) / Decimal(1_000_000_000)
        print(f"fee_lamports={fetched.fee_lamports}")
        print(f"fee_sol={sol}")
    print(f"bundle={_BUNDLE.relative_to(_ROOT)}")
    print(f"explorer=https://explorer.solana.com/tx/{sent.signature}")
    return 0


def _allowed_signers() -> set[str]:
    parsed = json.loads((_ROOT / "anchor-keys.json").read_text(encoding="utf-8"))
    keys = parsed.get("keys")
    if not isinstance(keys, list) or any(not isinstance(item, str) for item in keys):
        print("anchor-keys.json is invalid")
        return set()
    return set(keys)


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

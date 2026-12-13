"""Proofline MCP server on stdio. File module, not ``mcp_server/``.

Tools: ``generate_verified_memo``, ``verify_bundle``, ``get_receipt``.
Mainnet anchoring is not exposed. The CoinGecko key is never returned.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from proofline.paths import BUNDLES_DIR, fs_path
from proofline.report_run import ReportError, classify_query, run_report
from proofline.solana.rpc import HttpxRpc
from proofline.verifier.verify import load_anchor_keys
from proofline.verifier.verify import verify as verify_bundle_fn

server = MCPServer(
    "proofline",
    instructions=(
        "Solana token due-diligence memos. Every figure is bound to a CoinGecko "
        "receipt. Ambiguous tickers are listed and never guessed."
    ),
)


@server.tool()
def generate_verified_memo(mint_or_ticker: str, replay: bool = True) -> dict[str, Any]:
    """Build the fixed six-line memo. Replay uses recorded receipts and needs no key."""
    kind = classify_query(mint_or_ticker)
    try:
        outcome = run_report(
            mint_or_ticker,
            kind=kind,
            replay=replay,
            out=None,
            do_anchor=False,
        )
    except ReportError as exc:
        return {"ok": False, "error": str(exc)}
    if outcome.kind == "memo":
        return {
            "ok": True,
            "kind": "memo",
            "report_id": outcome.report_id,
            "path": None if outcome.path is None else str(outcome.path.as_posix()),
        }
    if outcome.kind == "blocked" and outcome.blocked is not None:
        return {
            "ok": False,
            "kind": "blocked",
            "rule": outcome.blocked.rule,
            "claim_id": outcome.blocked.claim_id,
            "detail": outcome.blocked.detail,
            "report_id": outcome.report_id,
        }
    if outcome.kind == "ambiguous" and outcome.candidates is not None:
        return {
            "ok": False,
            "kind": "ambiguous",
            "candidates": [
                {"name": row.name, "symbol": row.symbol, "coin_id": row.coin_id}
                for row in outcome.candidates
            ],
        }
    return {"ok": False, "kind": "unresolved"}


@server.tool()
def verify_bundle(bundle_path: str, offline: bool = False) -> dict[str, Any]:
    """Recompute the hash, replay the chain, re-run the firewall, and read the Memo."""
    path = fs_path(bundle_path)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"ok": False, "error": "bundle file is not JSON"}
    if not isinstance(payload, dict):
        return {"ok": False, "error": "bundle is not an object"}
    try:
        signers = load_anchor_keys()
    except ValueError:
        return {"status": "UNVERIFIED"}
    client: HttpxRpc | None = None
    if not offline:
        anchor = payload.get("anchor")
        cluster = anchor.get("cluster") if isinstance(anchor, dict) else None
        url = (
            "https://api.mainnet-beta.solana.com"
            if cluster != "devnet"
            else "https://api.devnet.solana.com"
        )
        client = HttpxRpc(url, attempts=1, backoff_s=(0.2,), deadline_s=3.9, attempt_timeout_s=1.2)
    try:
        result = verify_bundle_fn(
            payload,
            client,
            offline=offline,
            allowed_signers=signers,
        )
    finally:
        if client is not None:
            client.close()
    return {
        "status": result.status,
        "steps": [step.model_dump(mode="json") for step in result.steps],
    }


@server.tool()
def get_receipt(bundle_id: str, claim_id: str) -> dict[str, Any]:
    """Return the CoinGecko receipt binding for one claim on a saved bundle."""
    document = _bundle_by_id(bundle_id, BUNDLES_DIR)
    if document is None:
        return {"ok": False, "error": "bundle is missing"}
    report = document.get("report")
    if not isinstance(report, dict):
        return {"ok": False, "error": "report is missing"}
    claims = report.get("claims")
    if not isinstance(claims, list):
        return {"ok": False, "error": "claim is missing"}
    found: dict[str, Any] | None = None
    for claim in claims:
        if isinstance(claim, dict) and claim.get("claim_id") == claim_id:
            found = claim
            break
    if found is None:
        return {"ok": False, "error": "claim is missing"}
    binding = found.get("binding")
    if not isinstance(binding, dict) or binding.get("kind") != "receipt":
        return {
            "ok": True,
            "claim_id": claim_id,
            "kind": None if not isinstance(binding, dict) else binding.get("kind"),
        }
    return {
        "ok": True,
        "claim_id": claim_id,
        "receipt_id": binding.get("receipt_id"),
        "field_path": binding.get("field_path"),
        "unit": found.get("unit"),
        "metric": found.get("metric"),
    }


def run_stdio() -> None:
    """Serve tools over stdio."""
    server.run(transport="stdio")


def _bundle_by_id(bundle_id: str, directory: Path) -> dict[str, Any] | None:
    if not directory.is_dir():
        return None
    found: dict[str, Any] | None = None
    for path in sorted(directory.glob("*.json")):
        try:
            parsed = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(parsed, dict) and parsed.get("bundle_id") == bundle_id:
            if found is not None:
                return None
            found = parsed
    return found

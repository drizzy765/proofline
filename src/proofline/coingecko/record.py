"""Record one live response per confirmed endpoint for a single mint.

Each file is labelled ``recorded`` and stores the path, query, status, time,
and body. Request headers are not stored. The API key is stripped from the
body before the file is written. There is no default mint and no retry.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from proofline.coingecko.client import FetchResult, HttpxTransport, Transport, fetch
from proofline.coingecko.endpoints import SOLANA_NETWORK_ID
from proofline.config import Settings, load_settings

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUT_DIR = ROOT / "tests" / "fixtures" / "recorded"


def mint_calls(mint: str) -> list[tuple[str, dict[str, str], dict[str, str]]]:
    """Confirmed calls for one mint. Query params are only those the docs require.

    Optional params (``include``, ``holders``, ``page``, ``sort``) stay at the
    documented defaults by being omitted.
    """
    network = SOLANA_NETWORK_ID
    return [
        ("search", {}, {"query": mint}),
        ("onchain_token", {"network": network, "address": mint}, {}),
        (
            "onchain_token_pools",
            {"network": network, "token_address": mint},
            {},
        ),
        ("onchain_top_holders", {"network": network, "address": mint}, {}),
        ("onchain_token_info", {"network": network, "address": mint}, {}),
    ]


def record_mint(
    mint: str,
    settings: Settings,
    transport: Transport,
    out_dir: Path,
    now: datetime,
) -> list[Path]:
    """Write one JSON file per call. Prints ``endpoint_key`` and status only."""
    if not _mint_is_safe(mint):
        raise ValueError("mint is empty or contains a reserved character")
    out_dir.mkdir(parents=True, exist_ok=True)
    recorded_at = now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    secret = settings.coingecko_api_key_value()
    written: list[Path] = []
    for endpoint_key, path_params, query in mint_calls(mint):
        result = fetch(
            endpoint_key,
            path_params=path_params,
            query=query,
            settings=settings,
            transport=transport,
        )
        path = out_dir / f"{mint}-{endpoint_key}.json"
        path.write_text(_document(result, recorded_at, secret), encoding="utf-8")
        written.append(path)
        status = "error" if result.http_status is None else str(result.http_status)
        print(f"{result.endpoint_key} {status}", flush=True)
    return written


def main(argv: list[str] | None = None) -> int:
    """CLI entry. Exits when ``--mint`` is missing. Does not choose a mint."""
    parser = argparse.ArgumentParser(
        description="Record CoinGecko responses for one Solana mint."
    )
    parser.add_argument("--mint", required=True)
    args = parser.parse_args(argv)
    record_mint(
        args.mint,
        load_settings(),
        HttpxTransport(),
        DEFAULT_OUT_DIR,
        datetime.now(UTC),
    )
    return 0


def _mint_is_safe(mint: str) -> bool:
    if mint == "" or mint != mint.strip():
        return False
    return all(char not in mint for char in "/?#&=")


def _document(result: FetchResult, recorded_at: str, secret: str) -> str:
    raw_text = result.raw.decode("utf-8", errors="replace").replace(secret, "[redacted]")
    try:
        json.loads(raw_text if raw_text else "null")
        body_literal = raw_text if raw_text else "null"
    except json.JSONDecodeError:
        body_literal = json.dumps(raw_text)
    meta: dict[str, object] = {
        "label": "recorded",
        "recorded_at": recorded_at,
        "endpoint_key": result.endpoint_key,
        "http_status": result.http_status,
        "url_path": result.url_path,
        "params": result.params,
    }
    if result.error is not None:
        meta["error"] = result.error.replace(secret, "[redacted]")
    text = json.dumps(meta, indent=2, ensure_ascii=False)
    document = text[:-2] + ',\n  "body": ' + body_literal + "\n}\n"
    if secret:
        document = document.replace(secret, "[redacted]")
    return document

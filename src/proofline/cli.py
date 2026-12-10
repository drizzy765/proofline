"""Typer entry point. ``verify`` and ``serve`` do not load the CoinGecko key.

Importing this module does not read ``.env``. Report and ledger are not implemented.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated

import typer

from proofline.solana.anchor import DEVNET_RPC, MAINNET_RPC
from proofline.solana.rpc import HttpxRpc
from proofline.verifier.verify import EXIT_CODES, load_anchor_keys
from proofline.verifier.verify import verify as verify_bundle

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Solana token due-diligence memo.",
)
_CLUSTERS = {"devnet": DEVNET_RPC, "mainnet-beta": MAINNET_RPC}


@app.callback()
def main() -> None:
    """Solana token due-diligence memo."""


@app.command()
def verify(
    bundle: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    rpc: Annotated[str | None, typer.Option("--rpc")] = None,
    cluster: Annotated[str | None, typer.Option("--cluster")] = None,
    refetch: Annotated[bool, typer.Option("--refetch")] = False,
    offline: Annotated[bool, typer.Option("--offline")] = False,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Print VERIFIED only after a finalized memo read-back."""
    if cluster is not None and cluster not in _CLUSTERS:
        typer.echo("usage")
        raise typer.Exit(code=2)
    try:
        payload = json.loads(bundle.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        typer.echo("bundle file is not JSON")
        raise typer.Exit(code=2) from None
    if not isinstance(payload, dict):
        typer.echo("INVALID")
        raise typer.Exit(code=1)
    try:
        signers = load_anchor_keys()
    except ValueError:
        typer.echo("UNVERIFIED")
        raise typer.Exit(code=2) from None
    client: HttpxRpc | None = None
    if not offline:
        anchor = payload.get("anchor")
        named = cluster
        if named is None and isinstance(anchor, dict) and isinstance(anchor.get("cluster"), str):
            named = anchor["cluster"]
        url = (
            rpc
            if rpc is not None
            else _CLUSTERS.get(named if named is not None else "mainnet-beta")
        )
        if url is None:
            typer.echo("usage")
            raise typer.Exit(code=2)
        client = HttpxRpc(url)
    try:
        result = verify_bundle(
            payload,
            client,
            refetch=refetch,
            offline=offline,
            allowed_signers=signers,
        )
    finally:
        if client is not None:
            client.close()
    if as_json:
        typer.echo(json.dumps(result.model_dump(mode="json")))
    else:
        typer.echo(result.status)
    raise typer.Exit(code=EXIT_CODES[result.status])


def tamper_demo_enabled(environ: Mapping[str, str] | None = None) -> bool:
    """Return whether the tamper control is on.

    True only when ``PROOFLINE_ENABLE_TAMPER_DEMO`` is the string ``true``.
    This reads the mapping it is given, or the process environment. It does
    not read ``.env`` and it does not load the CoinGecko key.
    """
    source = os.environ if environ is None else environ
    return source.get("PROOFLINE_ENABLE_TAMPER_DEMO") == "true"


@app.command()
def serve(
    host: Annotated[str, typer.Option("--host")] = "127.0.0.1",
    port: Annotated[int, typer.Option("--port")] = 8000,
) -> None:
    """Serve the local report page. Does not read the CoinGecko key."""
    import uvicorn

    from proofline.api.app import create_app

    uvicorn.run(create_app(tamper_enabled=tamper_demo_enabled()), host=host, port=port)

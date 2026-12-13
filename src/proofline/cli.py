"""Typer entry point. ``verify`` and ``serve`` do not load the CoinGecko key.

Importing this module does not read ``.env``.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from typing import Annotated

import typer

from proofline.api.tamper import TamperError, tamper_copy
from proofline.paths import PROTECTED_BUNDLE, fs_path, posix_display
from proofline.solana.anchor import DEVNET_RPC, MAINNET_RPC
from proofline.solana.rpc import HttpxRpc
from proofline.verifier.verify import EXIT_CODES, VerifyResult, load_anchor_keys
from proofline.verifier.verify import verify as verify_bundle

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Solana token due-diligence memo.",
)
_CLUSTERS = {"devnet": DEVNET_RPC, "mainnet-beta": MAINNET_RPC}
_STEP_OK = {
    "V1": "schema",
    "V2": "bundle hash matches",
    "V3": "receipt chain intact",
    "V4": "claims bound",
    "V5": "on-chain memo matches",
}


@app.callback()
def main() -> None:
    """Solana token due-diligence memo."""


@app.command()
def verify(
    bundle: Annotated[str, typer.Argument()],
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
    path = fs_path(bundle)
    if not path.is_file():
        typer.echo("bundle file is not JSON")
        raise typer.Exit(code=2)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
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
        client = HttpxRpc(url, attempts=1, backoff_s=(0.2,), deadline_s=3.9, attempt_timeout_s=1.2)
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
        typer.echo(format_verify_text(result, payload))
    raise typer.Exit(code=EXIT_CODES[result.status])


@app.command()
def tamper(
    bundle: Annotated[str, typer.Argument()],
    out: Annotated[str, typer.Option("--out")],
) -> None:
    """Write a one-digit copy. The source file is not modified."""
    source = fs_path(bundle)
    destination = fs_path(out)
    if destination.name == PROTECTED_BUNDLE:
        typer.echo("refusing to overwrite the judge bundle")
        raise typer.Exit(code=2)
    if not source.is_file():
        typer.echo("bundle file is not JSON")
        raise typer.Exit(code=2)
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        typer.echo("bundle file is not JSON")
        raise typer.Exit(code=2) from None
    if not isinstance(payload, dict):
        typer.echo("bundle is not an object")
        raise typer.Exit(code=2)
    try:
        copied = tamper_copy(payload)
    except TamperError:
        typer.echo("bundle cannot be copied")
        raise typer.Exit(code=2) from None
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(copied, indent=2) + "\n", encoding="utf-8")
    typer.echo(posix_display(destination))


@app.command()
def report(
    mint: Annotated[str | None, typer.Option("--mint")] = None,
    ticker: Annotated[str | None, typer.Option("--ticker")] = None,
    replay: Annotated[bool, typer.Option("--replay")] = False,
    do_anchor: Annotated[bool, typer.Option("--anchor")] = False,
    out: Annotated[str | None, typer.Option("--out")] = None,
    cluster: Annotated[str, typer.Option("--cluster")] = "mainnet-beta",
) -> None:
    """Collect CoinGecko evidence and write one memo bundle."""
    if cluster not in _CLUSTERS:
        typer.echo("usage")
        raise typer.Exit(code=2)
    if (mint is None) == (ticker is None):
        typer.echo("usage")
        raise typer.Exit(code=2)
    from proofline.report_run import ReportError, run_report

    kind = "solana_mint" if mint is not None else "ticker"
    raw = mint if mint is not None else ticker
    if raw is None:
        typer.echo("usage")
        raise typer.Exit(code=2)
    out_path = fs_path(out) if out is not None else None
    try:
        outcome = run_report(
            raw,
            kind=kind,
            replay=replay,
            out=out_path,
            do_anchor=do_anchor,
            cluster=cluster,  # type: ignore[arg-type]
        )
    except ReportError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=2) from None
    if outcome.kind == "memo" and outcome.path is not None:
        typer.echo(posix_display(outcome.path))
        typer.echo(f"report_id {outcome.report_id}")
        return
    if outcome.kind == "blocked" and outcome.blocked is not None:
        typer.echo(f"BLOCKED {outcome.blocked.rule}")
        if outcome.path is not None:
            typer.echo(posix_display(outcome.path))
        raise typer.Exit(code=1)
    if outcome.kind == "ambiguous" and outcome.candidates is not None:
        typer.echo("ambiguous: more than one candidate")
        for candidate in outcome.candidates:
            typer.echo(f"{candidate.name} ({candidate.symbol})")
        raise typer.Exit(code=2)
    typer.echo("unresolved")
    raise typer.Exit(code=2)


@app.command()
def refresh(
    bundle: Annotated[str, typer.Argument()],
    out: Annotated[str | None, typer.Option("--out")] = None,
    do_anchor: Annotated[bool, typer.Option("--anchor")] = False,
    cluster: Annotated[str, typer.Option("--cluster")] = "mainnet-beta",
) -> None:
    """Refetch CoinGecko receipts into a new bundle. The source file is not written."""
    if cluster not in _CLUSTERS:
        typer.echo("usage")
        raise typer.Exit(code=2)
    source = fs_path(bundle)
    if not source.is_file():
        typer.echo("bundle file is not JSON")
        raise typer.Exit(code=2)
    from proofline.report_run import ReportError, run_refresh

    out_path = fs_path(out) if out is not None else None
    try:
        outcome = run_refresh(
            source,
            out=out_path,
            do_anchor=do_anchor,
            cluster=cluster,  # type: ignore[arg-type]
        )
    except ReportError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=2) from None
    if outcome.kind == "memo" and outcome.path is not None:
        typer.echo(posix_display(outcome.path))
        typer.echo(f"report_id {outcome.report_id}")
        return
    if outcome.kind == "blocked" and outcome.blocked is not None:
        typer.echo(f"BLOCKED {outcome.blocked.rule}")
        if outcome.path is not None:
            typer.echo(posix_display(outcome.path))
        raise typer.Exit(code=1)
    typer.echo("refresh failed")
    raise typer.Exit(code=2)


@app.command()
def bench() -> None:
    """Write raw logs under bench/runs/. Does not read the CoinGecko key."""
    from proofline.bench.metrics import from_run_dir
    from proofline.bench.runner import run_bench
    from proofline.paths import posix_display

    run_dir = run_bench()
    metrics = from_run_dir(run_dir)
    typer.echo(posix_display(run_dir))
    typer.echo(json.dumps(metrics))


@app.command()
def mcp() -> None:
    """Run the Proofline MCP server on stdio."""
    from proofline.mcp import run_stdio

    run_stdio()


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


def format_verify_text(result: VerifyResult, payload: Mapping[str, object]) -> str:
    """Human-readable verify output. The last line is the status."""
    lines: list[str] = []
    for step in result.steps:
        mark = {"ok": "[ok]  ", "fail": "[fail]", "skipped": "[skip]"}[step.status]
        lines.append(f"{mark} {_step_label(step.id, step.status, step.detail, payload)}")
    readback = result.readback
    if readback is not None and result.status == "VERIFIED":
        parts = [f"slot={readback.slot}", f"commitment={readback.commitment}"]
        if readback.block_time_text is not None:
            parts.append(f"block_time={readback.block_time_text}")
        if readback.endpoint is not None:
            parts.append(f"endpoint={readback.endpoint}")
        lines.append(f"[ok]  read-back ({', '.join(parts)})")
    lines.append(result.status)
    return "\n".join(lines)


def _step_label(step_id: str, status: str, detail: str, payload: Mapping[str, object]) -> str:
    if status == "fail":
        return detail
    if step_id == "V3":
        receipts = payload.get("receipts")
        count = len(receipts) if isinstance(receipts, list) else 0
        return f"receipt chain intact ({count} receipts)"
    if step_id == "V4":
        report = payload.get("report")
        claims = report.get("claims") if isinstance(report, dict) else None
        count = len(claims) if isinstance(claims, list) else 0
        return f"{count}/{count} claims bound"
    if step_id == "V5":
        anchor = payload.get("anchor")
        if isinstance(anchor, dict):
            cluster = anchor.get("cluster")
            signature = anchor.get("signature")
            if isinstance(cluster, str) and isinstance(signature, str):
                return f"on-chain memo matches (cluster={cluster}, sig={signature})"
    return _STEP_OK.get(step_id, detail)

"""FastAPI application. Report and proof pages read saved bundles.

The tamper control stays off unless ``tamper_enabled`` is true. ``rpc`` is
used only by that control. The default is no RPC client, so the report and
proof pages do not call out.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from proofline.api.report_page import default_bundles_dir
from proofline.api.routes_proof import register_proof_routes
from proofline.api.routes_reports import register_report_routes
from proofline.solana.rpc import Rpc

_STATIC = Path(__file__).resolve().parent / "static"


def create_app(
    bundles_dir: Path | None = None,
    *,
    rpc: Rpc | None = None,
    tamper_enabled: bool = False,
) -> FastAPI:
    """Build the local app. The default bundle directory is ``examples/bundles``."""
    directory = default_bundles_dir() if bundles_dir is None else bundles_dir
    app = FastAPI(title="Proofline")
    app.mount("/static", StaticFiles(directory=_STATIC), name="static")
    register_report_routes(app, directory, tamper_enabled=tamper_enabled)
    register_proof_routes(app, directory, rpc=rpc, tamper_enabled=tamper_enabled)
    return app

"""FastAPI application. The report page reads a saved bundle and does not call out.

``/proof`` and the tamper control stay unimplemented.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from proofline.api.report_page import default_bundles_dir
from proofline.api.routes_reports import register_report_routes

_STATIC = Path(__file__).resolve().parent / "static"


def create_app(bundles_dir: Path | None = None) -> FastAPI:
    """Build the local app. The default bundle directory is ``examples/bundles``."""
    app = FastAPI(title="Proofline")
    app.mount("/static", StaticFiles(directory=_STATIC), name="static")
    register_report_routes(app, default_bundles_dir() if bundles_dir is None else bundles_dir)
    return app

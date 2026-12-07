"""FastAPI application.

The home page starts a memo run. ``/r/hand-built`` still reads the saved bundle.
``/proof`` and the tamper control stay unimplemented.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from proofline.agent.store import RunStore, default_recorded_dir, default_runs_dir
from proofline.api.report_page import default_bundles_dir
from proofline.api.routes_home import page_templates, register_home_routes, run_views
from proofline.api.routes_reports import register_report_routes
from proofline.coingecko.catalog import load_catalog

_STATIC = Path(__file__).resolve().parent / "static"


def create_app(
    bundles_dir: Path | None = None,
    *,
    runs_dir: Path | None = None,
    recorded_dir: Path | None = None,
) -> FastAPI:
    """Build the local app. The default bundle directory is ``examples/bundles``."""
    app = FastAPI(title="Proofline")
    app.mount("/static", StaticFiles(directory=_STATIC), name="static")
    store = RunStore(default_runs_dir() if runs_dir is None else runs_dir)
    recorded = default_recorded_dir() if recorded_dir is None else recorded_dir
    templates = page_templates()
    report, line = run_views(store, templates, load_catalog())
    register_report_routes(
        app,
        default_bundles_dir() if bundles_dir is None else bundles_dir,
        run_report=report,
        run_line=line,
    )
    register_home_routes(app, store, recorded, templates)

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon() -> FileResponse:
        return FileResponse(_STATIC / "favicon.svg", media_type="image/svg+xml")

    return app

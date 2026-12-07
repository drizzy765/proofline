"""Report page routes. A mint or ticker is not accepted here."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from proofline.api.report_page import (
    ATTRIBUTION_TEXT,
    ATTRIBUTION_URL,
    VERIFIED_SENTENCE,
    ReportNotFound,
    ReportPageError,
    bound_line,
    load_report,
)
from proofline.coingecko.catalog import load_catalog

_TEMPLATES = Path(__file__).resolve().parent / "templates"


def register_report_routes(
    app: FastAPI,
    bundles_dir: Path,
    *,
    run_report: Callable[[Request, str], HTMLResponse | None] | None = None,
    run_line: Callable[[Request, str, str], HTMLResponse | None] | None = None,
) -> None:
    """Add ``GET /r/{id}`` and the receipt fragment. Bundle reads do not call out."""
    catalog = load_catalog()
    templates = Jinja2Templates(directory=_TEMPLATES)

    @app.get("/r/{report_id}", response_class=HTMLResponse)
    def report_page(request: Request, report_id: str) -> HTMLResponse:
        if run_report is not None:
            early = run_report(request, report_id)
            if early is not None:
                return early
        try:
            report = load_report(report_id, bundles_dir, catalog)
        except ReportNotFound:
            return templates.TemplateResponse(
                request,
                "missing.html",
                status_code=404,
            )
        except ReportPageError:
            return HTMLResponse("report cannot be shown", status_code=422)
        return templates.TemplateResponse(
            request,
            "report.html",
            {
                "report": report,
                "sentence": VERIFIED_SENTENCE,
                "attribution_text": ATTRIBUTION_TEXT,
                "attribution_url": ATTRIBUTION_URL,
            },
        )

    @app.get("/r/{report_id}/lines/{line_id}", response_class=HTMLResponse)
    def line_receipt(request: Request, report_id: str, line_id: str) -> HTMLResponse:
        if run_line is not None:
            early = run_line(request, report_id, line_id)
            if early is not None:
                return early
        try:
            report = load_report(report_id, bundles_dir, catalog)
            line = bound_line(report, line_id)
        except ReportNotFound:
            return HTMLResponse("receipt not found", status_code=404)
        except ReportPageError:
            return HTMLResponse("report cannot be shown", status_code=422)
        return templates.TemplateResponse(
            request,
            "receipt.html",
            {"line": line},
        )

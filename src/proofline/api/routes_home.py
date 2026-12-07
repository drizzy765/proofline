"""Home page and the run steps. Keys are not rendered."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qs

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from proofline.agent.resolve import ResolveError
from proofline.agent.runner import advance, create_run
from proofline.agent.store import RunNotFound, RunStore
from proofline.api.report_page import (
    ATTRIBUTION_TEXT,
    ATTRIBUTION_URL,
    VERIFIED_SENTENCE,
    ReportPageError,
    bound_line,
    view_document,
)
from proofline.coingecko.catalog import Catalog

_TEMPLATES = Path(__file__).resolve().parent / "templates"
_STEPS = ("Fetching", "Writing", "Checking")


def register_home_routes(
    app: FastAPI,
    store: RunStore,
    recorded_dir: Path,
    templates: Jinja2Templates,
) -> None:
    """Add ``GET /``, ``POST /runs``, and the step advance."""

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request,
            "home.html",
            {"runs": store.list_runs()},
        )

    @app.post("/runs", response_class=HTMLResponse)
    async def start_run(request: Request) -> HTMLResponse:
        fields = parse_qs((await request.body()).decode("utf-8"), keep_blank_values=True)
        query = fields.get("query", [""])[0]
        replay = fields.get("replay", [""])[0] == "on"
        try:
            run = create_run(store, query, replay=replay, now=datetime.now(UTC))
        except ResolveError as exc:
            return HTMLResponse(str(exc), status_code=400)
        return _progress(request, templates, run)

    @app.post("/runs/{run_id}/advance", response_class=HTMLResponse)
    def advance_run(request: Request, run_id: str) -> HTMLResponse:
        try:
            run = advance(
                store,
                run_id,
                recorded_dir=recorded_dir,
                now=datetime.now(UTC),
            )
        except RunNotFound:
            return HTMLResponse("run not found", status_code=404)
        if run.stage == "done" and run.outcome != "error":
            return HTMLResponse("", status_code=200, headers={"HX-Redirect": f"/r/{run.id}"})
        return _progress(request, templates, run)


def run_views(
    store: RunStore,
    templates: Jinja2Templates,
    catalog: Catalog,
) -> tuple[
    Callable[[Request, str], HTMLResponse | None],
    Callable[[Request, str, str], HTMLResponse | None],
]:
    """Return lookups for ``/r/{id}`` and a line fragment. Unknown ids return None."""

    def run_report(request: Request, report_id: str) -> HTMLResponse | None:
        try:
            run = store.load(report_id)
        except RunNotFound:
            return None
        credit = {"attribution_text": ATTRIBUTION_TEXT, "attribution_url": ATTRIBUTION_URL}
        if run.outcome == "released":
            try:
                report = view_document(store.read_document(report_id, "bundle.json"), catalog)
            except (RunNotFound, ReportPageError):
                return HTMLResponse("report cannot be shown", status_code=422)
            return templates.TemplateResponse(
                request,
                "report.html",
                {
                    "report": report,
                    "sentence": VERIFIED_SENTENCE,
                    **credit,
                },
            )
        if run.outcome == "blocked":
            return templates.TemplateResponse(
                request,
                "block.html",
                {"run": run, **credit},
            )
        if run.outcome == "ambiguous":
            return templates.TemplateResponse(
                request,
                "candidates.html",
                {"run": run, **credit},
            )
        if run.outcome == "unresolved":
            return templates.TemplateResponse(
                request,
                "unresolved.html",
                {"run": run, **credit},
            )
        if run.outcome == "error":
            return templates.TemplateResponse(request, "run_error.html", {"run": run})
        return HTMLResponse("This run is not finished.", status_code=409)

    def run_line(request: Request, report_id: str, line_id: str) -> HTMLResponse | None:
        try:
            run = store.load(report_id)
        except RunNotFound:
            return None
        if run.outcome != "released":
            return HTMLResponse("receipt not found", status_code=404)
        try:
            report = view_document(store.read_document(report_id, "bundle.json"), catalog)
            line = bound_line(report, line_id)
        except RunNotFound:
            return HTMLResponse("receipt not found", status_code=404)
        except ReportPageError:
            return HTMLResponse("report cannot be shown", status_code=422)
        return templates.TemplateResponse(request, "receipt.html", {"line": line})

    return run_report, run_line


def page_templates() -> Jinja2Templates:
    """Templates shared by the home page and the report page."""
    return Jinja2Templates(directory=_TEMPLATES)


def _progress(request: Request, templates: Jinja2Templates, run) -> HTMLResponse:
    order = {"fetching": 0, "writing": 1, "checking": 2, "done": 3}
    marker = run.stopped if run.outcome == "error" and run.stopped else run.stage
    current = order[marker]
    steps = []
    for index, name in enumerate(_STEPS):
        if index < current:
            state = "done"
        elif index == current:
            state = "current"
        else:
            state = "waiting"
        steps.append({"name": name, "state": state})
    return templates.TemplateResponse(
        request,
        "progress.html",
        {"run": run, "steps": steps, "auto": run.stage != "done"},
    )

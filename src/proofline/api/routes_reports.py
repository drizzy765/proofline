"""Report page routes, the home form, and replay/live memo creation."""

from __future__ import annotations

import hmac
import json
import time
from pathlib import Path
from urllib.parse import parse_qs

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from proofline.api.rate_limit import IpRateLimit
from proofline.api.report_page import (
    ATTRIBUTION_TEXT,
    ATTRIBUTION_URL,
    VERIFIED_SENTENCE,
    ReportNotFound,
    ReportPageError,
    bound_line,
    load_blocked,
    load_report,
)
from proofline.coingecko.catalog import load_catalog
from proofline.paths import RECORDED_MINT
from proofline.report_run import ReportError, classify_query, run_report

_TEMPLATES = Path(__file__).resolve().parent / "templates"


def register_report_routes(
    app: FastAPI,
    bundles_dir: Path,
    *,
    tamper_enabled: bool = False,
    judge_passcode: str = "",
    rate_limit: IpRateLimit | None = None,
) -> None:
    """Add home, ``GET /r/{id}``, receipt fragments, and POST /api/reports."""
    catalog = load_catalog()
    templates = Jinja2Templates(directory=_TEMPLATES)
    limiter = rate_limit if rate_limit is not None else IpRateLimit()

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request,
            "home.html",
            {
                "attribution_text": ATTRIBUTION_TEXT,
                "attribution_url": ATTRIBUTION_URL,
                "error": None,
            },
        )

    @app.get("/r/{report_id}", response_class=HTMLResponse)
    def report_page(request: Request, report_id: str) -> HTMLResponse:
        try:
            report = load_report(report_id, bundles_dir, catalog)
        except ReportNotFound:
            try:
                blocked = load_blocked(report_id, bundles_dir)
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
                "blocked.html",
                {
                    "blocked": blocked,
                    "attribution_text": ATTRIBUTION_TEXT,
                    "attribution_url": ATTRIBUTION_URL,
                },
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
                "tamper_enabled": tamper_enabled,
            },
        )

    @app.get("/r/{report_id}/lines/{line_id}", response_class=HTMLResponse)
    def line_receipt(request: Request, report_id: str, line_id: str) -> HTMLResponse:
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

    @app.post("/")
    @app.post("/api/reports")
    async def create_report(request: Request) -> HTMLResponse:
        fields = await _form(request)
        query = fields.get("query", "").strip()
        mode = fields.get("mode", "replay")
        passcode = fields.get("passcode", "")
        if query == "":
            return _home_error(request, templates, "mint or ticker is empty")
        if mode == "live":
            if not _passcode_ok(passcode, judge_passcode):
                return _home_error(request, templates, "live run needs the judge passcode")
            ip = request.client.host if request.client is not None else "unknown"
            if not limiter.allow(ip, time.time()):
                return _home_error(request, templates, "live run rate limit")
        elif mode != "replay":
            return _home_error(request, templates, "mode is unknown")
        kind = classify_query(query)
        if mode == "replay" and (kind != "solana_mint" or query != RECORDED_MINT):
            return _home_error(
                request,
                templates,
                "replay only runs the recorded mint",
            )
        try:
            outcome = run_report(
                query,
                kind=kind,
                replay=mode == "replay",
                out=None,
                do_anchor=False,
                bundles_dir=bundles_dir,
            )
        except ReportError as exc:
            return _home_error(request, templates, str(exc))
        if outcome.kind in {"memo", "blocked"}:
            return RedirectResponse(url=f"/r/{outcome.report_id}", status_code=303)
        if outcome.kind == "ambiguous" and outcome.candidates is not None:
            names = ", ".join(f"{row.name} ({row.symbol})" for row in outcome.candidates)
            return _home_error(request, templates, f"ambiguous: {names}")
        return _home_error(request, templates, "unresolved")


def _home_error(request: Request, templates: Jinja2Templates, message: str) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "home.html",
        {
            "attribution_text": ATTRIBUTION_TEXT,
            "attribution_url": ATTRIBUTION_URL,
            "error": message,
        },
        status_code=400,
    )


def _passcode_ok(provided: str, expected: str) -> bool:
    if expected == "":
        return False
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


async def _form(request: Request) -> dict[str, str]:
    content_type = request.headers.get("content-type", "")
    try:
        raw = await request.body()
    except (UnicodeError, ValueError):
        return {}
    if "application/json" in content_type:
        try:
            payload = json.loads(raw)
        except (json.JSONDecodeError, UnicodeError, ValueError):
            return {}
        if not isinstance(payload, dict):
            return {}
        return {
            key: value
            for key, value in payload.items()
            if isinstance(key, str) and isinstance(value, str)
        }
    if "application/x-www-form-urlencoded" not in content_type:
        return {}
    try:
        text = raw.decode("utf-8")
    except UnicodeError:
        return {}
    parsed = parse_qs(text, keep_blank_values=True)
    return {key: values[0] for key, values in parsed.items() if len(values) == 1}

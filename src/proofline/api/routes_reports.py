"""Report page routes, the home form, and replay/live memo creation."""

from __future__ import annotations

import hmac
import json
import math
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qs

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from proofline.api.demo_artifacts import highlight_numbers, load_artifacts
from proofline.api.json_api import (
    batch_json_payload,
    compare_payload,
    created_payload,
    error_payload,
    freshness_payload,
    html_or_json,
    meta_payload,
    receipt_json_response,
    recorded_groups_payload,
    report_json_response,
    wants_json,
)
from proofline.api.rate_limit import IpRateLimit
from proofline.api.recorded import (
    RECORDED_MEMOS,
    candidate_view,
    display_title,
    live_free_queries,
    name_symbol,
    replay_help,
    resolve_recorded,
    unique_mint_count,
)
from proofline.api.report_page import (
    ATTRIBUTION_TEXT,
    ATTRIBUTION_URL,
    VERIFIED_SENTENCE,
    ReportNotFound,
    ReportPageError,
    age_text,
    anchor_explorer_url,
    anchor_signature,
    bound_line,
    bundle_cluster,
    citation_text,
    derived_reads,
    find_bundle_path,
    freshness_fields,
    is_anchored,
    load_blocked,
    load_report,
    recorded_at_text,
    reread_stamp_text,
    verify_command,
)
from proofline.api.session import client_key
from proofline.api.tamper import TamperError, tamper_visible_copy
from proofline.api.ticker_receipt import (
    is_ticker_query,
    receipt_for_report,
    search_candidates,
    ticker_receipt,
)
from proofline.claims.render import RenderError, format_value
from proofline.coingecko.catalog import load_catalog
from proofline.report_run import ReportError, run_report
from proofline.verifier.verify import verify as verify_bundle

_TEMPLATES = Path(__file__).resolve().parent / "templates"


def register_report_routes(
    app: FastAPI,
    bundles_dir: Path,
    *,
    tamper_enabled: bool = False,
    judge_passcode: str = "",
    rate_limit: IpRateLimit | None = None,
    replay_rate_limit: IpRateLimit | None = None,
) -> None:
    """Add home, ``GET /r/{id}``, receipt fragments, and POST /api/reports."""
    catalog = load_catalog()
    templates = Jinja2Templates(directory=_TEMPLATES)
    limiter = rate_limit if rate_limit is not None else IpRateLimit()
    replay_limiter = (
        replay_rate_limit
        if replay_rate_limit is not None
        else IpRateLimit(max_events=10, window_s=60)
    )

    @app.get("/api/meta")
    def meta() -> dict[str, object]:
        return meta_payload(
            tamper_enabled=tamper_enabled,
            bundles_dir=bundles_dir,
            catalog=catalog,
            live_free=live_free_queries(),
        )

    @app.get("/api/reports/{report_id}", response_model=None)
    def report_json(report_id: str, via: str = "") -> JSONResponse:
        return report_json_response(
            report_id,
            bundles_dir,
            catalog,
            tamper_enabled=tamper_enabled,
            via=via,
        )

    @app.get("/api/reports/{report_id}/lines/{line_id}", response_model=None)
    def line_receipt_json(report_id: str, line_id: str) -> JSONResponse:
        return receipt_json_response(report_id, line_id, bundles_dir, catalog)

    @app.get("/api/compare", response_model=None)
    def compare(a: str = "", b: str = "") -> JSONResponse:
        return compare_payload(a, b, bundles_dir, catalog, tamper_enabled=tamper_enabled)

    @app.get("/api/batch")
    def batch_json(q: str = "") -> JSONResponse:
        return JSONResponse(batch_json_payload(q, bundles_dir, catalog))

    @app.get("/api/blocks", response_model=None)
    def blocks_json() -> JSONResponse:
        artifacts = load_artifacts()
        if artifacts is None:
            return JSONResponse(
                {"kind": "missing", "error": "demo artifact is not available"},
                status_code=404,
            )
        return JSONResponse(artifacts)

    @app.get("/blocks", response_class=HTMLResponse)
    def blocks_page(request: Request) -> HTMLResponse:
        artifacts = load_artifacts()
        baseline_html = (
            highlight_numbers(str(artifacts["baseline"]["text"])) if artifacts is not None else None
        )
        return templates.TemplateResponse(
            request,
            "blocks.html",
            {
                "attribution_text": ATTRIBUTION_TEXT,
                "attribution_url": ATTRIBUTION_URL,
                "artifacts": artifacts,
                "baseline_html": baseline_html,
            },
        )

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request) -> HTMLResponse:
        context = _base_home(None, bundles_dir)
        context["preview"] = _preview_context(bundles_dir, catalog)
        context["tamper_enabled"] = tamper_enabled
        return templates.TemplateResponse(request, "home.html", context)

    @app.get("/r/{report_id}", response_class=HTMLResponse)
    def report_page(request: Request, report_id: str, via: str = "") -> HTMLResponse:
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
        try:
            path = find_bundle_path(report_id, bundles_dir)
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError, ReportNotFound, ReportPageError):
            return HTMLResponse("report cannot be shown", status_code=422)
        if not isinstance(document, dict):
            return HTMLResponse("report cannot be shown", status_code=422)
        cluster = bundle_cluster(document)
        named = name_symbol(report.subject_id) if report.subject_id is not None else None
        bundle_hash = document.get("bundle_hash")
        disclosure, source_id = freshness_fields(document)
        anchored = is_anchored(document)
        template_name = "report.html" if anchored else "report_unanchored.html"
        return templates.TemplateResponse(
            request,
            template_name,
            {
                "report": report,
                "sentence": VERIFIED_SENTENCE,
                "attribution_text": ATTRIBUTION_TEXT,
                "attribution_url": ATTRIBUTION_URL,
                "tamper_enabled": tamper_enabled,
                "anchored": anchored,
                "signature": anchor_signature(document),
                "explorer_url": anchor_explorer_url(document),
                "recorded_age": age_text(report.created_at, datetime.now(UTC)),
                "recorded_at_text": recorded_at_text(report.created_at),
                "freshness_disclosure": disclosure,
                "source_report_id": source_id,
                "reread_stamp": (
                    reread_stamp_text(report.created_at) if source_id is not None else None
                ),
                "name": named[0] if named is not None else None,
                "symbol": named[1] if named is not None else None,
                "title": display_title(named[0], named[1]) if named is not None else None,
                "bundle_hash": bundle_hash if isinstance(bundle_hash, str) else None,
                "derived": derived_reads(report),
                "share_path": f"/r/{report.report_id}",
                "verify_command": verify_command(path.name, cluster),
                "ticker_receipt": receipt_for_report(report_id, via),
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
        named = name_symbol(report.subject_id) if report.subject_id is not None else None
        citation = citation_text(line, name=named[0] if named is not None else None)
        try:
            path = find_bundle_path(report_id, bundles_dir)
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError, ReportNotFound, ReportPageError):
            document = None
        if isinstance(document, dict):
            bundle_hash = document.get("bundle_hash")
            citation = citation_text(
                line,
                name=named[0] if named is not None else None,
                bundle_hash=bundle_hash if isinstance(bundle_hash, str) else None,
                signature=anchor_signature(document),
            )
        return templates.TemplateResponse(
            request,
            "receipt.html",
            {"line": line, "citation": citation},
        )

    @app.get("/batch", response_class=HTMLResponse)
    def batch_page(request: Request, q: str = "") -> HTMLResponse:
        payload = batch_json_payload(q, bundles_dir, catalog)
        return templates.TemplateResponse(
            request,
            "batch.html",
            {
                "q": q,
                "rows": payload["rows"],
                "attribution_text": ATTRIBUTION_TEXT,
                "attribution_url": ATTRIBUTION_URL,
            },
        )

    @app.get("/compare", response_class=HTMLResponse)
    def compare_page(request: Request, a: str = "", b: str = "") -> HTMLResponse:
        message: str | None = None
        status_code = 200
        left = None
        right = None
        if a == "" and b == "":
            pass
        elif a == "" or b == "":
            message = "compare needs two report ids"
            status_code = 400
        elif a == b:
            message = "compare needs two different reports"
            status_code = 400
        else:
            try:
                left = load_report(a, bundles_dir, catalog)
                right = load_report(b, bundles_dir, catalog)
            except ReportNotFound:
                message = "one of those reports does not exist"
                status_code = 404
            except ReportPageError:
                message = "report cannot be shown"
                status_code = 422
        return templates.TemplateResponse(
            request,
            "compare.html",
            {
                "left": left,
                "right": right,
                "message": message,
                "attribution_text": ATTRIBUTION_TEXT,
                "attribution_url": ATTRIBUTION_URL,
            },
            status_code=status_code,
        )

    @app.get("/r/{report_id}/bundle.json", response_model=None)
    def download_bundle(report_id: str) -> FileResponse | HTMLResponse:
        try:
            path = find_bundle_path(report_id, bundles_dir)
        except ReportNotFound:
            return HTMLResponse("bundle not found", status_code=404)
        except ReportPageError:
            return HTMLResponse("report cannot be shown", status_code=422)
        return FileResponse(
            path,
            media_type="application/json",
            filename=path.name,
        )

    @app.post("/api/reports/{report_id}/freshness", response_model=None)
    def freshness_panel(request: Request, report_id: str) -> HTMLResponse | JSONResponse:
        try:
            path = find_bundle_path(report_id, bundles_dir)
            document = json.loads(path.read_text(encoding="utf-8"))
        except ReportNotFound:
            return html_or_json(request, "report not found", 404)
        except (OSError, UnicodeError, json.JSONDecodeError, ReportPageError):
            return html_or_json(request, "report cannot be shown", 422)
        if not isinstance(document, dict):
            return html_or_json(request, "report cannot be shown", 422)
        result = verify_bundle(document, offline=True, refetch=True)
        report = document.get("report")
        created_at = report.get("created_at") if isinstance(report, dict) else None
        created = created_at if isinstance(created_at, str) else None
        if wants_json(request):
            return JSONResponse(freshness_payload(result, created))
        return templates.TemplateResponse(
            request,
            "freshness.html",
            {
                "freshness": result.freshness,
                "created_at": created,
                "created_at_text": recorded_at_text(created) if created else "",
            },
        )

    @app.post("/", response_model=None)
    @app.post("/api/reports", response_model=None)
    async def create_report(request: Request) -> HTMLResponse | JSONResponse | RedirectResponse:
        fields = await _form(request)
        query = fields.get("query", "").strip()
        if query == "":
            query = fields.get("mint", "").strip() or fields.get("ticker", "").strip()
        mode = fields.get("mode", "replay")
        passcode = fields.get("passcode", "")
        json_out = wants_json(request)
        anchor = fields.get("anchor", "").strip().lower()
        if anchor not in {"", "false", "0", "no"}:
            if json_out:
                return error_payload("web never anchors")
            return _home_error(request, templates, bundles_dir, "web never anchors")
        if query == "":
            if json_out:
                return error_payload("mint or ticker is empty")
            return _home_error(request, templates, bundles_dir, "mint or ticker is empty")
        if mode == "live":
            live_recorded = resolve_recorded(query)
            if live_recorded is None and not _passcode_ok(passcode, judge_passcode):
                if json_out:
                    return error_payload("live run needs the judge passcode")
                return _home_error(request, templates, bundles_dir, "live run needs the judge passcode")
            retry = limiter.allow(client_key(request), time.time())
            if retry is not None:
                return _rate_limited(
                    request,
                    templates,
                    bundles_dir,
                    json_out=json_out,
                    retry=retry,
                    message="The live run is busy right now.",
                )
        elif mode != "replay":
            if json_out:
                return error_payload("mode is unknown")
            return _home_error(request, templates, bundles_dir, "mode is unknown")
        if mode == "replay":
            retry = replay_limiter.allow(client_key(request), time.time())
            if retry is not None:
                return _rate_limited(
                    request,
                    templates,
                    bundles_dir,
                    json_out=json_out,
                    retry=retry,
                    message="You've opened a lot of memos in a minute.",
                )
            recorded = resolve_recorded(query)
            if recorded is None:
                candidates = search_candidates(query)
                if candidates is not None and len(candidates) > 1:
                    if json_out:
                        return JSONResponse(
                            {
                                "kind": "ambiguous",
                                "recorded_count": unique_mint_count(),
                                "candidates": [
                                    candidate_view(row.name, row.symbol, row.coin_id)
                                    for row in candidates
                                ],
                            },
                            status_code=409,
                        )
                    return templates.TemplateResponse(
                        request,
                        "ambiguous.html",
                        {
                            "candidates": [
                                candidate_view(row.name, row.symbol, row.coin_id)
                                for row in candidates
                            ],
                            "recorded_count": unique_mint_count(),
                            "attribution_text": ATTRIBUTION_TEXT,
                            "attribution_url": ATTRIBUTION_URL,
                        },
                        status_code=409,
                    )
                if json_out:
                    return JSONResponse(
                        {
                            "kind": "error",
                            "error": replay_help(),
                            "recorded": [
                                {
                                    "name": memo["name"],
                                    "symbol": memo["symbol"],
                                    "share_path": f"/r/{memo['report_id']}",
                                }
                                for memo in RECORDED_MEMOS
                            ],
                        },
                        status_code=400,
                    )
                return _home_error(
                    request,
                    templates,
                    bundles_dir,
                    replay_help(),
                )
            via = query.strip() if is_ticker_query(query) else ""
            share = f"/r/{recorded['report_id']}"
            if via:
                share = f"{share}?via={via}"
            receipt = ticker_receipt(via, chosen_id=recorded["coingecko_id"]) if via else None
            if json_out:
                return JSONResponse(
                    {
                        "kind": "memo",
                        "report_id": recorded["report_id"],
                        "share_path": share,
                        "via": via or None,
                        "ticker_receipt": receipt,
                    }
                )
            return RedirectResponse(url=share, status_code=303)
        try:
            # A recorded ticker uses its recorded mint, so the live run is on
            # one explicit token and never a guessed search row.
            recorded_live = resolve_recorded(query)
            live_query = recorded_live["mint"] if recorded_live is not None else query
            live_kind = (
                "solana_mint"
                if recorded_live is not None or not is_ticker_query(query)
                else "ticker"
            )
            outcome = run_report(
                live_query,
                kind=live_kind,
                replay=False,
                out=None,
                do_anchor=False,
                bundles_dir=bundles_dir,
            )
        except ReportError as exc:
            if json_out:
                return error_payload(str(exc))
            return _home_error(request, templates, bundles_dir, str(exc))
        if outcome.kind in {"memo", "blocked"}:
            if json_out:
                return JSONResponse(created_payload(kind=outcome.kind, report_id=outcome.report_id))
            return RedirectResponse(url=f"/r/{outcome.report_id}", status_code=303)
        if outcome.kind == "ambiguous" and outcome.candidates is not None:
            if json_out:
                return JSONResponse(
                    {
                        "kind": "ambiguous",
                        "recorded_count": unique_mint_count(),
                        "candidates": [
                            candidate_view(row.name, row.symbol, row.coin_id)
                            for row in outcome.candidates
                        ],
                    },
                    status_code=409,
                )
            return templates.TemplateResponse(
                request,
                "ambiguous.html",
                {
                    "candidates": [
                        candidate_view(row.name, row.symbol, row.coin_id)
                        for row in outcome.candidates
                    ],
                    "recorded_count": unique_mint_count(),
                    "attribution_text": ATTRIBUTION_TEXT,
                    "attribution_url": ATTRIBUTION_URL,
                },
                status_code=409,
            )
        if json_out:
            return error_payload("unresolved")
        return _home_error(request, templates, bundles_dir, "unresolved")


def _base_home(
    error: str | None, bundles_dir: Path | None = None
) -> dict[str, object]:
    groups, _recorded = recorded_groups_payload(bundles_dir)
    return {
        "attribution_text": ATTRIBUTION_TEXT,
        "attribution_url": ATTRIBUTION_URL,
        "sentence": VERIFIED_SENTENCE,
        "error": error,
        "recorded_groups": groups,
        "recorded_count": len(groups) if groups else unique_mint_count(),
        "preview": None,
    }


def _preview_context(bundles_dir: Path, catalog) -> dict[str, object] | None:
    """The recorded Bonk memo rendered as a landing receipt card, or None."""
    try:
        report = load_report("hand-built", bundles_dir, catalog)
        path = find_bundle_path("hand-built", bundles_dir)
        document = json.loads(path.read_text(encoding="utf-8"))
    except (ReportNotFound, ReportPageError, OSError, UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(document, dict):
        return None
    named = name_symbol(report.subject_id) if report.subject_id is not None else None
    bundle_hash = document.get("bundle_hash")
    cluster = bundle_cluster(document)
    disclosure, source_id = freshness_fields(document)
    line_texts = {line.line_id: line.button_text for line in report.lines}
    published_hash = bundle_hash if isinstance(bundle_hash, str) else None
    tampered_hash: str | None = None
    tampered_price: str | None = None
    try:
        tampered = tamper_visible_copy(document)
        raw_tampered_hash = tampered.get("bundle_hash")
        if isinstance(raw_tampered_hash, str):
            tampered_hash = raw_tampered_hash
        for before, after in zip(
            document["report"]["claims"],
            tampered["report"]["claims"],
            strict=True,
        ):
            if before.get("value") != after.get("value"):
                tampered_price = format_value(after["value"], after["unit"])
                break
    except (TamperError, RenderError, KeyError, TypeError):
        tampered_hash = None
        tampered_price = None
    return {
        "report": report,
        "name": named[0] if named is not None else None,
        "symbol": named[1] if named is not None else None,
        "title": display_title(named[0], named[1]) if named is not None else None,
        "anchored": is_anchored(document),
        "signature": anchor_signature(document),
        "explorer_url": anchor_explorer_url(document),
        "recorded_age": age_text(report.created_at, datetime.now(UTC)),
        "recorded_at_text": recorded_at_text(report.created_at),
        "freshness_disclosure": disclosure,
        "source_report_id": source_id,
        "reread_stamp": (
            reread_stamp_text(report.created_at) if source_id is not None else None
        ),
        "bundle_hash": published_hash,
        "published_hash_short": _short_hash(published_hash),
        "tampered_hash_short": _short_hash(tampered_hash),
        "price_text": line_texts.get("price_usd", "not available from CoinGecko"),
        "tampered_price_text": tampered_price
        or line_texts.get("price_usd", "not available from CoinGecko"),
        "market_cap_text": line_texts.get("market_cap_usd", "not available from CoinGecko"),
        "liquidity_text": line_texts.get(
            "pool_liquidity_usd", "not available from CoinGecko"
        ),
        "derived": derived_reads(report),
        "share_path": f"/r/{report.report_id}",
        "verify_command": verify_command(path.name, cluster),
    }


def _short_hash(value: str | None) -> str | None:
    if value is None or len(value) <= 12:
        return value
    return f"{value[:8]}…{value[-4:]}"


def _home_error(
    request: Request,
    templates: Jinja2Templates,
    bundles_dir: Path | None,
    message: str,
    *,
    status_code: int = 400,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "home.html",
        _base_home(message, bundles_dir),
        status_code=status_code,
    )


def _rate_limited(
    request: Request,
    templates: Jinja2Templates,
    bundles_dir: Path | None,
    *,
    json_out: bool,
    retry: float,
    message: str,
) -> HTMLResponse | JSONResponse:
    """429 with a human sentence and a correct Retry-After. Never a developer string."""
    wait = max(1, math.ceil(retry))
    full = f"{message} Try again in {wait} seconds."
    if json_out:
        response: HTMLResponse | JSONResponse = JSONResponse(
            {"kind": "rate_limited", "error": full, "retry_after": wait},
            status_code=429,
        )
    else:
        response = _home_error(request, templates, bundles_dir, full, status_code=429)
    response.headers["Retry-After"] = str(wait)
    return response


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
        parsed: dict[str, str] = {}
        for key, value in payload.items():
            if not isinstance(key, str):
                continue
            if isinstance(value, str):
                parsed[key] = value
            elif key == "anchor" and value is True:
                parsed[key] = "true"
        return parsed
    if "application/x-www-form-urlencoded" not in content_type:
        return {}
    try:
        text = raw.decode("utf-8")
    except UnicodeError:
        return {}
    parsed = parse_qs(text, keep_blank_values=True)
    return {key: values[0] for key, values in parsed.items() if len(values) == 1}

"""JSON payloads for the Next.js app. HTML templates stay in place."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse

from proofline.api.batch import batch_payload as build_batch
from proofline.api.recorded import grouped_memos, name_symbol, unique_mint_count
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
from proofline.api.ticker_receipt import receipt_for_report
from proofline.coingecko.catalog import Catalog
from proofline.paths import RECORDED_MINT
from proofline.timestamps import format_iso_stamp
from proofline.verifier.verify import VerifyResult, failure_message


def wants_json(request: Request) -> bool:
    """True when the client asks for JSON and not HTML (HTMX keeps HTML)."""
    accept = request.headers.get("accept", "").lower()
    return "application/json" in accept and "text/html" not in accept


def cors_origins() -> list[str]:
    """Allowed browser origins. Default is local Next.js."""
    raw = os.environ.get("PROOFLINE_CORS_ORIGINS", "http://localhost:3000")
    return [item.strip() for item in raw.split(",") if item.strip()]


def cors_origin_regex() -> str:
    """Vercel preview and production hosts until the exact origin is in env."""
    return r"https://[a-z0-9.-]+\.vercel\.app"


def html_or_json(request: Request, message: str, status_code: int) -> HTMLResponse | JSONResponse:
    """HTML error for HTMX; JSON error when the client asked for JSON."""
    if wants_json(request):
        return error_payload(message, status_code=status_code)
    return HTMLResponse(message, status_code=status_code)


def _read_stamp(report_id: str, bundles_dir: Path | None) -> dict[str, str]:
    """Created-at text for one recorded bundle. Empty strings when unreadable."""
    created: str | None = None
    if bundles_dir is not None:
        try:
            path = find_bundle_path(report_id, bundles_dir)
            document = json.loads(path.read_text(encoding="utf-8"))
            report = document.get("report") if isinstance(document, dict) else None
            value = report.get("created_at") if isinstance(report, dict) else None
            if isinstance(value, str) and value != "":
                created = value
        except (
            OSError,
            UnicodeError,
            json.JSONDecodeError,
            ReportNotFound,
            ReportPageError,
        ):
            created = None
    if created is None:
        return {"created_at": "", "recorded_at_text": "", "age": ""}
    return {
        "created_at": created,
        "recorded_at_text": recorded_at_text(created),
        "age": age_text(created, datetime.now(UTC)),
    }


def recorded_groups_payload(
    bundles_dir: Path | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Grouped reads and the flat list the old surfaces still consume."""
    groups: list[dict[str, Any]] = []
    recorded: list[dict[str, Any]] = []
    for group in grouped_memos():
        reads = group["reads"]
        assert isinstance(reads, list)
        read_payloads: list[dict[str, Any]] = []
        for memo in reads:
            stamp = _read_stamp(memo["report_id"], bundles_dir)
            read_payloads.append(
                {
                    "report_id": memo["report_id"],
                    "name": memo["name"],
                    "symbol": memo["symbol"],
                    "share_path": f"/r/{memo['report_id']}",
                    **stamp,
                }
            )
        first = read_payloads[0] if read_payloads else None
        if first is not None:
            recorded.append(
                {
                    "report_id": first["report_id"],
                    "name": first["name"],
                    "symbol": first["symbol"],
                    "mint": group["mint"],
                    "share_path": first["share_path"],
                    "read_count": len(read_payloads),
                    **{
                        key: first[key]
                        for key in ("created_at", "recorded_at_text", "age")
                    },
                }
            )
        groups.append(
            {
                "mint": group["mint"],
                "name": group["name"],
                "symbol": group["symbol"],
                "share_path": group["share_path"],
                "read_count": len(read_payloads),
                "reads": read_payloads,
            }
        )
    return groups, recorded


def meta_payload(
    *,
    tamper_enabled: bool,
    bundles_dir: Path | None = None,
    catalog: Catalog | None = None,
    live_free: list[str] | None = None,
) -> dict[str, Any]:
    """Landing config. No secrets. Grouped by mint so a re-read is not a token."""
    groups, recorded = recorded_groups_payload(bundles_dir)
    return {
        "recorded_id": "hand-built",
        "recorded_mint": RECORDED_MINT,
        "recorded_count": len(groups) if len(groups) else unique_mint_count(),
        "recorded": recorded,
        "recorded_groups": groups,
        "sentence": VERIFIED_SENTENCE,
        "attribution_text": ATTRIBUTION_TEXT,
        "attribution_url": ATTRIBUTION_URL,
        "tamper_enabled": tamper_enabled,
        "live_free": live_free or [],
        "github": "https://github.com/drizzy765/proofline",
    }


def memo_payload(
    report_id: str,
    directory: Path,
    catalog: Catalog,
    *,
    tamper_enabled: bool,
    via: str = "",
) -> dict[str, Any]:
    """One saved memo for the Next.js report page."""
    report = load_report(report_id, directory, catalog)
    path = find_bundle_path(report_id, directory)
    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise ReportPageError("bundle is not an object")
    cluster = bundle_cluster(document)
    named = name_symbol(report.subject_id) if report.subject_id is not None else None
    bundle_hash = document.get("bundle_hash")
    disclosure, source_id = freshness_fields(document)
    reread = reread_stamp_text(report.created_at) if source_id is not None else None
    anchored = is_anchored(document)
    return {
        "kind": "memo",
        "sentence": VERIFIED_SENTENCE,
        "attribution_text": ATTRIBUTION_TEXT,
        "attribution_url": ATTRIBUTION_URL,
        "tamper_enabled": tamper_enabled,
        "anchored": anchored,
        "signature": anchor_signature(document),
        "explorer_url": anchor_explorer_url(document),
        "bundle_hash": bundle_hash if isinstance(bundle_hash, str) else None,
        "recorded_age": age_text(report.created_at, datetime.now(UTC)),
        "recorded_at_text": recorded_at_text(report.created_at),
        "is_reread": source_id is not None,
        "reread_stamp": reread,
        "name": named[0] if named is not None else None,
        "symbol": named[1] if named is not None else None,
        "derived": [
            {"text": read.text, "fn": read.fn, "fn_version": read.fn_version}
            for read in derived_reads(report)
        ],
        "share_path": f"/r/{report.report_id}",
        "bundle_href": f"/r/{report.report_id}/bundle.json",
        "verify_command": verify_command(path.name, cluster) if anchored else "",
        "freshness_disclosure": disclosure,
        "source_report_id": source_id,
        "ticker_receipt": receipt_for_report(report_id, via),
        "report": report.model_dump(mode="json"),
    }


def report_json_response(
    report_id: str,
    directory: Path,
    catalog: Catalog,
    *,
    tamper_enabled: bool,
    via: str = "",
) -> JSONResponse:
    """Memo, blocked, or missing JSON."""
    try:
        return JSONResponse(
            memo_payload(
                report_id,
                directory,
                catalog,
                tamper_enabled=tamper_enabled,
                via=via,
            )
        )
    except ReportNotFound:
        try:
            blocked = load_blocked(report_id, directory)
        except ReportNotFound:
            return JSONResponse(
                {"kind": "missing", "error": "No report with that id."}, status_code=404
            )
        except ReportPageError:
            return JSONResponse(
                {"kind": "error", "error": "report cannot be shown"}, status_code=422
            )
        return JSONResponse(
            {
                "kind": "blocked",
                "blocked": blocked.model_dump(mode="json"),
                "attribution_text": ATTRIBUTION_TEXT,
                "attribution_url": ATTRIBUTION_URL,
            }
        )
    except ReportPageError:
        return JSONResponse({"kind": "error", "error": "report cannot be shown"}, status_code=422)


def receipt_json_response(
    report_id: str,
    line_id: str,
    directory: Path,
    catalog: Catalog,
) -> JSONResponse:
    """One bound line and its receipt."""
    try:
        report = load_report(report_id, directory, catalog)
        line = bound_line(report, line_id)
        path = find_bundle_path(report_id, directory)
        document = json.loads(path.read_text(encoding="utf-8"))
    except ReportNotFound:
        return JSONResponse({"kind": "missing", "error": "receipt not found"}, status_code=404)
    except ReportPageError:
        return JSONResponse({"kind": "error", "error": "report cannot be shown"}, status_code=422)
    except (OSError, UnicodeError, json.JSONDecodeError):
        return JSONResponse({"kind": "error", "error": "report cannot be shown"}, status_code=422)
    named = name_symbol(report.subject_id) if report.subject_id is not None else None
    bundle_hash = document.get("bundle_hash") if isinstance(document, dict) else None
    citation = citation_text(
        line,
        name=named[0] if named is not None else None,
        bundle_hash=bundle_hash if isinstance(bundle_hash, str) else None,
        signature=anchor_signature(document) if isinstance(document, dict) else None,
    )
    return JSONResponse(
        {
            "kind": "receipt",
            "line": line.model_dump(mode="json"),
            "citation": citation,
        }
    )


def freshness_payload(result: VerifyResult, created_at: str | None) -> dict[str, Any]:
    """Refetch panel. Never a VERIFIED status."""
    return {
        "kind": "freshness",
        "created_at": created_at,
        "created_at_text": format_iso_stamp(created_at) if created_at else "",
        "claims": [{"id": row.claim_id, "status": row.status} for row in result.freshness],
        "note": (
            "This check is not VERIFIED. Freshness is a separate refetch. "
            "Public bundles carry excerpts, so each cited claim stays not_checked "
            "and CoinGecko is not called."
        ),
    }


def verify_payload(result: VerifyResult) -> dict[str, Any]:
    """Check chain now or tamper. Status is the verifier status."""
    return {
        "status": result.status,
        "steps": [step.model_dump(mode="json") for step in result.steps],
        "readback": result.readback.model_dump(mode="json") if result.readback else None,
        "message": failure_message(result),
    }


def error_payload(message: str, status_code: int = 400) -> JSONResponse:
    """Form or live-run failure."""
    return JSONResponse({"kind": "error", "error": message}, status_code=status_code)


def created_payload(*, kind: str, report_id: str) -> dict[str, Any]:
    """JSON stand-in for the HTML 303 to /r/{id}."""
    return {"kind": kind, "report_id": report_id, "share_path": f"/r/{report_id}"}


def compare_payload(
    left_id: str,
    right_id: str,
    directory: Path,
    catalog: Catalog,
    *,
    tamper_enabled: bool,
) -> JSONResponse:
    """Two saved memos. Disk only."""
    if left_id == "" or right_id == "":
        return error_payload("compare needs two report ids")
    if left_id == right_id:
        return error_payload("compare needs two different reports")
    left = report_json_response(left_id, directory, catalog, tamper_enabled=tamper_enabled)
    left_body = json.loads(left.body)
    if left.status_code != 200:
        return left
    if left_body.get("kind") != "memo":
        return error_payload("compare needs two saved memos")
    right = report_json_response(right_id, directory, catalog, tamper_enabled=tamper_enabled)
    right_body = json.loads(right.body)
    if right.status_code != 200:
        return right
    if right_body.get("kind") != "memo":
        return error_payload("compare needs two saved memos")
    return JSONResponse({"kind": "compare", "a": left_body, "b": right_body})


def batch_json_payload(raw: str, directory: Path, catalog: Catalog) -> dict[str, Any]:
    """Ten-mint table. Unknown queries stay in the rows; this is always 200."""
    return build_batch(raw, directory, catalog)

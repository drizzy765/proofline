"""Proof list and the tamper control.

``GET /proof`` reads saved bundles and does not call Solana. ``POST
/api/demo/tamper`` runs only when the app was created with the control
enabled. Otherwise it returns 404 and does not build an RPC client.
"""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import parse_qs

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from proofline.api.json_api import html_or_json, verify_payload, wants_json
from proofline.api.proof_page import (
    ProofPageError,
    ProofRow,
    UnknownClusterError,
    load_document,
    proof_rows,
)
from proofline.api.report_page import ATTRIBUTION_TEXT, ATTRIBUTION_URL
from proofline.api.tamper import TamperError, tamper_copy
from proofline.solana.anchor import DEVNET_RPC, MAINNET_RPC
from proofline.solana.rpc import HttpxRpc, Rpc
from proofline.verifier.verify import failure_message, verify

_TEMPLATES = Path(__file__).resolve().parent / "templates"
_RPC_URLS = {"mainnet-beta": MAINNET_RPC, "devnet": DEVNET_RPC}


def register_proof_routes(
    app: FastAPI,
    bundles_dir: Path,
    *,
    rpc: Rpc | None = None,
    tamper_enabled: bool = False,
) -> None:
    """Add the proof list and, when enabled, the tamper control."""
    templates = Jinja2Templates(directory=_TEMPLATES)

    @app.get("/proof", response_class=HTMLResponse)
    def proof_page(request: Request) -> HTMLResponse:
        rows = _rows(bundles_dir)
        return templates.TemplateResponse(
            request,
            "proof.html",
            {
                "rows": rows,
                "attribution_text": ATTRIBUTION_TEXT,
                "attribution_url": ATTRIBUTION_URL,
            },
        )

    @app.get("/api/proof")
    def proof_json() -> list[ProofRow]:
        return _rows(bundles_dir)

    @app.post("/api/demo/tamper", response_model=None)
    async def demo_tamper(request: Request) -> HTMLResponse | JSONResponse:
        if not tamper_enabled:
            return html_or_json(request, "not found", 404)
        report_id = await _report_id(request)
        if report_id is None:
            return html_or_json(request, "not found", 404)
        try:
            document = load_document(report_id, bundles_dir)
        except ProofPageError:
            return html_or_json(request, "not found", 404)
        try:
            copied = tamper_copy(document)
        except TamperError:
            return html_or_json(request, "report cannot be shown", 422)
        client, owned = _open_rpc(document, rpc)
        try:
            result = verify(copied, client)
        finally:
            if owned is not None:
                owned.close()
        if wants_json(request):
            return JSONResponse(verify_payload(result))
        return templates.TemplateResponse(
            request,
            "tamper.html",
            {
                "status": result.status,
                "steps": result.steps,
                "readback": result.readback,
                "message": failure_message(result),
            },
        )

    @app.post("/api/proof/verify", response_model=None)
    async def check_chain(request: Request) -> HTMLResponse | JSONResponse:
        report_id = await _report_id(request)
        if report_id is None:
            return html_or_json(request, "not found", 404)
        try:
            document = load_document(report_id, bundles_dir)
        except ProofPageError:
            return html_or_json(request, "not found", 404)
        client, owned = _open_rpc(document, rpc)
        try:
            result = verify(document, client, cache_ttl_s=120)
        finally:
            if owned is not None:
                owned.close()
        if wants_json(request):
            return JSONResponse(verify_payload(result))
        return templates.TemplateResponse(
            request,
            "tamper.html",
            {
                "status": result.status,
                "steps": result.steps,
                "readback": result.readback,
                "message": failure_message(result),
            },
        )


def _rows(bundles_dir: Path) -> list[ProofRow]:
    try:
        return proof_rows(bundles_dir)
    except (UnknownClusterError, ProofPageError):
        raise HTTPException(status_code=422, detail="proof cannot be shown") from None


def _open_rpc(document: dict[str, object], rpc: Rpc | None) -> tuple[Rpc | None, HttpxRpc | None]:
    """Return the RPC to read with, and the client this call must close.

    An injected client is not closed here. No client is built when ``rpc``
    was passed in.
    """
    if rpc is not None:
        return rpc, None
    anchor = document.get("anchor")
    cluster = anchor.get("cluster") if isinstance(anchor, dict) else None
    url = _RPC_URLS.get(cluster) if isinstance(cluster, str) else None
    if url is None:
        return None, None
    client = HttpxRpc(url, attempts=1, backoff_s=(0.2,), deadline_s=3.9, attempt_timeout_s=1.2)
    return client, client


async def _report_id(request: Request) -> str | None:
    """Read ``report_id`` from a JSON body or an HTMX form post.

    The form body is parsed here. This does not import ``python-multipart``.
    """
    content_type = request.headers.get("content-type", "")
    try:
        raw = await request.body()
    except (UnicodeError, ValueError):
        return None
    if "application/json" in content_type:
        try:
            payload = json.loads(raw)
        except (json.JSONDecodeError, UnicodeError, ValueError):
            return None
        if not isinstance(payload, dict):
            return None
        report_id = payload.get("report_id")
        if isinstance(report_id, str) and report_id != "":
            return report_id
        return None
    if "application/x-www-form-urlencoded" not in content_type:
        return None
    try:
        text = raw.decode("utf-8")
    except UnicodeError:
        return None
    values = parse_qs(text, keep_blank_values=False).get("report_id")
    if values is not None and len(values) == 1 and values[0] != "":
        return values[0]
    return None

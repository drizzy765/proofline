"""FastAPI application. Report and proof pages read saved bundles.

The tamper control stays off unless ``tamper_enabled`` is true. ``rpc`` is
used by that control and by ``Check chain now``. GET / and GET /proof do not
call out. Live POST /api/reports never sends a Solana tx.
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from proofline.api.json_api import cors_origin_regex, cors_origins
from proofline.api.rate_limit import IpRateLimit
from proofline.api.report_page import default_bundles_dir
from proofline.api.routes_proof import register_proof_routes
from proofline.api.routes_reports import register_report_routes
from proofline.api.session import COOKIE_NAME, new_cookie, read_session
from proofline.solana.rpc import Rpc

_STATIC = Path(__file__).resolve().parent / "static"


def create_app(
    bundles_dir: Path | None = None,
    *,
    rpc: Rpc | None = None,
    tamper_enabled: bool = False,
    judge_passcode: str | None = None,
    rate_limit: IpRateLimit | None = None,
    replay_rate_limit: IpRateLimit | None = None,
) -> FastAPI:
    """Build the local app. The default bundle directory is ``examples/bundles``."""
    directory = default_bundles_dir() if bundles_dir is None else bundles_dir
    passcode = (
        os.environ.get("PROOFLINE_JUDGE_PASSCODE", "") if judge_passcode is None else judge_passcode
    )
    app = FastAPI(title="Proofline")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins(),
        allow_origin_regex=cors_origin_regex(),
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Accept", "Content-Type"],
    )
    app.mount("/static", StaticFiles(directory=_STATIC), name="static")

    @app.middleware("http")
    async def _session_cookie(request: Request, call_next):
        response = await call_next(request)
        if read_session(request.cookies) is None:
            response.set_cookie(
                COOKIE_NAME,
                new_cookie(),
                max_age=60 * 60 * 24,
                httponly=True,
                samesite="none",
                secure=True,
                path="/",
            )
        return response

    @app.get("/health")
    def health() -> dict[str, bool]:
        return {"ok": True}

    register_report_routes(
        app,
        directory,
        tamper_enabled=tamper_enabled,
        judge_passcode=passcode,
        rate_limit=rate_limit,
        replay_rate_limit=replay_rate_limit,
    )
    register_proof_routes(app, directory, rpc=rpc, tamper_enabled=tamper_enabled)
    return app

"""Proofline MCP tools. Offline. No CoinGecko key."""

from __future__ import annotations

import asyncio
from pathlib import Path

from proofline.mcp import server

_ROOT = Path(__file__).resolve().parents[1]
_BUNDLE = _ROOT / "examples" / "bundles" / "bonk-2026-12-05.json"


def test_mcp_verify_bundle_and_get_receipt() -> None:
    async def _run() -> None:
        tools = await server.list_tools()
        names = {tool.name for tool in tools}
        assert names == {"generate_verified_memo", "verify_bundle", "get_receipt"}
        verified = await server.call_tool(
            "verify_bundle",
            {"bundle_path": _BUNDLE.as_posix(), "offline": True},
        )
        payload = verified.structured_content
        assert payload is not None
        assert payload["status"] == "UNVERIFIED"
        receipt = await server.call_tool(
            "get_receipt",
            {"bundle_id": "hand-built", "claim_id": "c1"},
        )
        body = receipt.structured_content
        assert body is not None
        assert body["ok"] is True
        assert body["claim_id"] == "c1"
        assert body["field_path"]
        assert "COINGECKO" not in str(body)

    asyncio.run(_run())

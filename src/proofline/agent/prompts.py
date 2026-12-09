"""Instructions for the fixed memo. The model returns one JSON object."""

from __future__ import annotations

SYSTEM_PROMPT = (
    "Return one JSON object for schema proofline.memo/v1 and no other text. "
    "Copy every value from the excerpts. Do not estimate, round, or add a number "
    "that is not in the excerpts. Use only the receipt ids and field paths in the "
    "excerpts. The six line ids, in order, are price_usd, market_cap_usd, fdv_usd, "
    "pool_liquidity_usd, top_holder_concentration, and security_flag. "
    "A line with no excerpt is unavailable and its text is exactly "
    "not available from CoinGecko. top_holder_concentration is calculator "
    "top_n_share version v1 over the holder_share_pct excerpts. "
    "security_flag is an entity. Its name is the excerpt value. "
    "report_id and run_id must be the ids in the request."
)

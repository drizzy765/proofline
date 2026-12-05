"""Confirmed CoinGecko path templates.

Paths have no host and no API key. The host comes from ``config.py``. Field
paths stay out of this module until a recorded response exists.

Confirmed 2026-12-05 from the CoinGecko docs:

- search: https://docs.coingecko.com/reference/search-data
- onchain_token: https://docs.coingecko.com/reference/token-data-contract-address
- onchain_token_pools: https://docs.coingecko.com/reference/top-pools-contract-address
- onchain_top_holders: https://docs.coingecko.com/reference/top-token-holders-token-address
- onchain_token_info: https://docs.coingecko.com/reference/token-info-contract-address

``onchain_token_pools`` uses the path parameter ``token_address``. The other
on-chain templates use ``address``.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Endpoint:
    """One documented path template."""

    key: str
    path: str
    doc_url: str


SOLANA_NETWORK_ID = "solana"

ENDPOINTS: dict[str, Endpoint] = {
    "search": Endpoint(
        key="search",
        path="/search",
        doc_url="https://docs.coingecko.com/reference/search-data",
    ),
    "onchain_token": Endpoint(
        key="onchain_token",
        path="/onchain/networks/{network}/tokens/{address}",
        doc_url="https://docs.coingecko.com/reference/token-data-contract-address",
    ),
    "onchain_token_pools": Endpoint(
        key="onchain_token_pools",
        path="/onchain/networks/{network}/tokens/{token_address}/pools",
        doc_url="https://docs.coingecko.com/reference/top-pools-contract-address",
    ),
    "onchain_top_holders": Endpoint(
        key="onchain_top_holders",
        path="/onchain/networks/{network}/tokens/{address}/top_holders",
        doc_url="https://docs.coingecko.com/reference/top-token-holders-token-address",
    ),
    "onchain_token_info": Endpoint(
        key="onchain_token_info",
        path="/onchain/networks/{network}/tokens/{address}/info",
        doc_url="https://docs.coingecko.com/reference/token-info-contract-address",
    ),
}


def format_path(endpoint_key: str, **params: str) -> str:
    """Fill a confirmed template. Raises ``KeyError`` for an unknown endpoint or placeholder."""
    return ENDPOINTS[endpoint_key].path.format(**params)

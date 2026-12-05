"""Confirmed CoinGecko path templates. No hosts and no keys."""

from __future__ import annotations

from proofline.coingecko.endpoints import ENDPOINTS, SOLANA_NETWORK_ID, format_path

EXPECTED = {
    "search": "/search",
    "onchain_token": "/onchain/networks/{network}/tokens/{address}",
    "onchain_token_pools": "/onchain/networks/{network}/tokens/{token_address}/pools",
    "onchain_top_holders": "/onchain/networks/{network}/tokens/{address}/top_holders",
    "onchain_token_info": "/onchain/networks/{network}/tokens/{address}/info",
}


def test_paths_match_the_documented_templates() -> None:
    assert set(ENDPOINTS) == set(EXPECTED)
    for key, path in EXPECTED.items():
        assert ENDPOINTS[key].path == path
        assert ENDPOINTS[key].doc_url.startswith("https://docs.coingecko.com/")


def test_paths_have_no_host_or_key() -> None:
    for endpoint in ENDPOINTS.values():
        assert endpoint.path.startswith("/")
        assert "://" not in endpoint.path
        assert "api-key" not in endpoint.path
        assert "CG-" not in endpoint.path


def test_solana_network_id_and_token_path() -> None:
    assert SOLANA_NETWORK_ID == "solana"
    rendered = format_path("onchain_token", network=SOLANA_NETWORK_ID, address="Mint111")
    assert rendered == "/onchain/networks/solana/tokens/Mint111"

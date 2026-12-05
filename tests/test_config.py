"""Settings hide the CoinGecko key."""

from __future__ import annotations

import pytest

from proofline.config import ConfigError, load_settings

FAKE_KEY = "test-key-not-real"


def test_analyst_plan_uses_pro_host_and_header() -> None:
    settings = load_settings(
        _env_file=None,
        coingecko_api_key=FAKE_KEY,
        coingecko_plan="analyst",
    )

    assert settings.coingecko_base_url == "https://pro-api.coingecko.com/api/v3"
    assert settings.coingecko_header_name == "x-cg-pro-api-key"
    assert settings.coingecko_api_key_value() == FAKE_KEY


def test_demo_plan_uses_demo_host_and_header() -> None:
    settings = load_settings(
        _env_file=None,
        coingecko_api_key=FAKE_KEY,
        coingecko_plan="demo",
    )

    assert settings.coingecko_base_url == "https://api.coingecko.com/api/v3"
    assert settings.coingecko_header_name == "x-cg-demo-api-key"


def test_repr_and_log_context_hide_the_key() -> None:
    settings = load_settings(
        _env_file=None,
        coingecko_api_key=FAKE_KEY,
        coingecko_plan="analyst",
    )

    assert FAKE_KEY not in str(settings)
    assert FAKE_KEY not in repr(settings)
    assert FAKE_KEY not in str(settings.log_context())


def test_unknown_plan_error_does_not_include_the_key() -> None:
    with pytest.raises(ConfigError) as caught:
        load_settings(
            _env_file=None,
            coingecko_api_key=FAKE_KEY,
            coingecko_plan="nope",
        )

    assert FAKE_KEY not in str(caught.value)


def test_empty_key_raises() -> None:
    with pytest.raises(ConfigError) as caught:
        load_settings(
            _env_file=None,
            coingecko_api_key="",
            coingecko_plan="analyst",
        )

    assert str(caught.value) == "CoinGecko API key is empty"
    assert FAKE_KEY not in str(caught.value)

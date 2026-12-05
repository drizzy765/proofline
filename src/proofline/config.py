"""Environment settings.

The CoinGecko key is read from ``COINGECKO_API_KEY`` and leaves this module only
through ``coingecko_api_key_value``, which the HTTP client will call. ``str``,
``repr``, and ``log_context`` omit it.

Hosts and header names, confirmed from CoinGecko's docs:

- Paid plans, including Analyst: ``https://pro-api.coingecko.com/api/v3`` and
  header ``x-cg-pro-api-key``.
  https://docs.coingecko.com/reference/authentication
  https://docs.coingecko.com/docs/setting-up-your-api-key
- Demo: ``https://api.coingecko.com/api/v3`` and header ``x-cg-demo-api-key``.
  https://docs.coingecko.com/demo/reference/authentication

``load_settings`` raises ``ConfigError``. An empty key uses the message
``CoinGecko API key is empty``. Any other validation failure uses
``invalid CoinGecko settings`` and does not attach the underlying error, because
that error repeats the supplied key.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

ANALYST_BASE_URL = "https://pro-api.coingecko.com/api/v3"
DEMO_BASE_URL = "https://api.coingecko.com/api/v3"
ANALYST_HEADER = "x-cg-pro-api-key"
DEMO_HEADER = "x-cg-demo-api-key"

_MISSING = object()


class ConfigError(Exception):
    """Settings are missing or not valid. The message never contains the API key."""


class Settings(BaseSettings):
    """Process settings. Construct through ``load_settings``."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    coingecko_api_key: SecretStr = Field(min_length=1, repr=False)
    coingecko_plan: Literal["analyst", "demo"]

    @property
    def coingecko_base_url(self) -> str:
        """API root with no trailing slash."""
        if self.coingecko_plan == "analyst":
            return ANALYST_BASE_URL
        return DEMO_BASE_URL

    @property
    def coingecko_header_name(self) -> str:
        """Header the client must use. The key is never placed in the query string."""
        if self.coingecko_plan == "analyst":
            return ANALYST_HEADER
        return DEMO_HEADER

    def coingecko_api_key_value(self) -> str:
        """Return the key for the CoinGecko client. Do not log the result."""
        return self.coingecko_api_key.get_secret_value()

    def log_context(self) -> dict[str, str]:
        """Fields that are safe to log."""
        return {
            "coingecko_plan": self.coingecko_plan,
            "coingecko_base_url": self.coingecko_base_url,
        }

    def __repr__(self) -> str:
        return (
            f"Settings(coingecko_plan={self.coingecko_plan!r}, "
            f"coingecko_base_url={self.coingecko_base_url!r})"
        )

    def __str__(self) -> str:
        return self.__repr__()


def load_settings(**overrides: Any) -> Settings:
    """Load settings. Keyword arguments override environment variables.

    Pass ``_env_file=None`` to ignore ``.env``. Never logs the key.
    """
    supplied = overrides.get("coingecko_api_key", _MISSING)
    if supplied is not _MISSING and _is_blank(supplied):
        raise ConfigError("CoinGecko API key is empty")
    try:
        return Settings(**overrides)
    except ValidationError as exc:
        if _error_is_empty_key(exc):
            raise ConfigError("CoinGecko API key is empty") from None
        raise ConfigError("invalid CoinGecko settings") from None


def _is_blank(value: object) -> bool:
    if isinstance(value, SecretStr):
        return value.get_secret_value() == ""
    return value == ""


def _error_is_empty_key(exc: ValidationError) -> bool:
    for err in exc.errors():
        if err.get("loc") != ("coingecko_api_key",):
            continue
        raw = err.get("input")
        if isinstance(raw, SecretStr):
            return raw.get_secret_value() == ""
        if raw == "":
            return True
    return False

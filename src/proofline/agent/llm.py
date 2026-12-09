"""OpenAI-compatible chat client.

``LLM_BASE_URL``, ``LLM_MODEL``, and ``LLM_API_KEY`` are read from the process
environment or from ``.env``. The key is sent only as an Authorization header.
It is not put in the URL, a receipt, a log line, or an exception message.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol

from dotenv import dotenv_values
from pydantic import SecretStr, ValidationError

from proofline.agent.prompts import SYSTEM_PROMPT
from proofline.canonical import CanonicalError, canonical_json, loads
from proofline.claims.models import Memo


class LlmError(Exception):
    """The model settings are missing or the call failed. The message has no secrets."""


class LlmTransport(Protocol):
    """One chat request. Implementations must not log ``headers``."""

    def send(self, url: str, headers: dict[str, str], body: bytes) -> tuple[int, bytes]:
        """Return the status code and the raw body."""


@dataclass(frozen=True)
class LlmSettings:
    """Model call settings. ``repr`` omits the key."""

    base_url: str
    model: str
    api_key: SecretStr | None

    def __repr__(self) -> str:
        return f"LlmSettings(model={self.model!r})"


class HttpxLlm:
    """httpx transport. Redirects stay off."""

    def send(self, url: str, headers: dict[str, str], body: bytes) -> tuple[int, bytes]:
        import httpx

        timeout = httpx.Timeout(60.0)
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            response = client.post(url, headers=headers, content=body)
            return response.status_code, response.content


def load_llm_settings(env_file: str | None = ".env") -> LlmSettings:
    """Load model settings. A name set in the process environment wins, even when empty.

    Raises ``LlmError`` with ``model settings are missing`` when the base URL or
    the model name is empty. Never logs the key.
    """
    file_values: dict[str, str | None] = {}
    if env_file:
        loaded = dotenv_values(env_file)
        file_values = {key: value for key, value in loaded.items()}
    base = _pick("LLM_BASE_URL", file_values)
    model = _pick("LLM_MODEL", file_values)
    if base == "" or model == "":
        raise LlmError("model settings are missing")
    secret = _pick("LLM_API_KEY", file_values)
    return LlmSettings(
        base_url=base,
        model=model,
        api_key=None if secret == "" else SecretStr(secret),
    )


def complete(
    settings: LlmSettings,
    user: str,
    *,
    transport: LlmTransport | None = None,
) -> str:
    """Send one chat request and return the message text.

    Raises ``LlmError`` when the call fails or the body is not a chat response.
    The key is removed from the returned text when it appears there.
    """
    url = settings.base_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        url = url + "/chat/completions"
    headers = {"content-type": "application/json"}
    secret = ""
    if settings.api_key is not None:
        secret = settings.api_key.get_secret_value()
        headers["authorization"] = "Bearer " + secret
    payload = canonical_json(
        {
            "model": settings.model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user},
            ],
        }
    )
    caller = transport if transport is not None else HttpxLlm()
    try:
        status, raw = caller.send(url, headers, payload)
    except Exception:  # noqa: BLE001 -- transport text can repeat the key
        raise LlmError("the model call failed") from None
    if secret:
        raw = raw.replace(secret.encode("utf-8"), b"[redacted]")
    if status != 200:
        raise LlmError("the model call failed")
    try:
        parsed = loads(raw)
    except CanonicalError:
        raise LlmError("the model call failed") from None
    content = _message_content(parsed)
    if secret:
        content = content.replace(secret, "[redacted]")
    return content


def parse_memo(text: str) -> Memo:
    """Parse a memo object. Raises ``LlmError`` when the text is not a memo."""
    try:
        parsed = loads(text.strip())
    except CanonicalError:
        raise LlmError("the model did not return a memo") from None
    try:
        return Memo.model_validate(parsed)
    except ValidationError:
        raise LlmError("the model did not return a memo") from None


def _pick(name: str, file_values: dict[str, str | None]) -> str:
    if name in os.environ:
        return os.environ[name].strip()
    raw = file_values.get(name)
    if not isinstance(raw, str):
        return ""
    return raw.strip()


def _message_content(parsed: object) -> str:
    if not isinstance(parsed, dict):
        raise LlmError("the model call failed")
    choices = parsed.get("choices")
    if not isinstance(choices, list) or not choices:
        raise LlmError("the model call failed")
    first = choices[0]
    if not isinstance(first, dict):
        raise LlmError("the model call failed")
    message = first.get("message")
    if not isinstance(message, dict):
        raise LlmError("the model call failed")
    content = message.get("content")
    if not isinstance(content, str) or content.strip() == "":
        raise LlmError("the model call failed")
    return content

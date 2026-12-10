"""OpenAI-compatible chat completion through an injected transport.

The caller passes ``base_url``. This module does not read ``.env`` and does
not construct an HTTP client. The path appended to ``base_url`` is
``/chat/completions``, which is the path on OpenAI's chat completions
reference relative to a versioned root such as ``https://api.openai.com/v1``.

Request JSON has two top-level keys: ``model`` and ``messages``. A non-2xx
status, a body with no message content, or a transport failure raises
``LlmError``. The message is ``status <code>``, ``missing content``, or
``transport``. The response body is not included.
"""

from __future__ import annotations

import json
from typing import Protocol

from proofline.canonical import CanonicalError, loads


class LlmError(Exception):
    """The model call did not return message content. The text has no body."""


class LlmTransport(Protocol):
    """One chat-completions POST. Implementations must not log ``body``."""

    def send(self, method: str, url: str, body: bytes) -> tuple[int, bytes]:
        """Perform the request."""


def complete(
    messages: list[dict[str, str]],
    *,
    model: str,
    transport: LlmTransport,
    base_url: str,
) -> str:
    """Return ``choices[0].message.content``.

    Raises ``LlmError`` when the transport fails, the status is outside
    2xx, or the body has no content string.
    """
    payload = {"model": model, "messages": messages}
    url = base_url.rstrip("/") + "/chat/completions"
    raw = json.dumps(payload).encode("utf-8")
    try:
        status, content = transport.send("POST", url, raw)
    except Exception as exc:
        raise LlmError("transport") from exc
    if status < 200 or status >= 300:
        raise LlmError(f"status {status}")
    return _content(content)


def _content(content: bytes) -> str:
    try:
        parsed = loads(content)
    except CanonicalError as exc:
        raise LlmError("missing content") from exc
    if not isinstance(parsed, dict):
        raise LlmError("missing content")
    choices = parsed.get("choices")
    if not isinstance(choices, list) or not choices:
        raise LlmError("missing content")
    first = choices[0]
    if not isinstance(first, dict):
        raise LlmError("missing content")
    message = first.get("message")
    if not isinstance(message, dict):
        raise LlmError("missing content")
    text = message.get("content")
    if not isinstance(text, str):
        raise LlmError("missing content")
    return text

"""Chat completion against a fake transport. No socket and no .env."""

from __future__ import annotations

import inspect
import json

import pytest

from proofline.agent import llm
from proofline.agent.llm import LlmError, complete


class _Scripted:
    def __init__(self, status: int, body: bytes, *, explode: bool = False) -> None:
        self.status = status
        self.body = body
        self.explode = explode
        self.sent: tuple[str, str, bytes] | None = None

    def send(self, method: str, url: str, body: bytes) -> tuple[int, bytes]:
        self.sent = (method, url, body)
        if self.explode:
            raise RuntimeError("do-not-leak-xyz")
        return self.status, self.body


def test_request_has_model_and_messages_only() -> None:
    transport = _Scripted(200, b'{"choices":[{"message":{"content":"ok"}}]}')

    text = complete(
        [{"role": "user", "content": "draft"}],
        model="scripted",
        transport=transport,
        base_url="https://models.example/v1/",
    )

    assert text == "ok"
    assert transport.sent is not None
    method, url, raw = transport.sent
    assert method == "POST"
    assert url == "https://models.example/v1/chat/completions"
    assert set(json.loads(raw)) == {"model", "messages"}


def test_errors_hide_the_body() -> None:
    status = _Scripted(500, b'{"secret_body":"do-not-leak-xyz"}')
    with pytest.raises(LlmError) as status_error:
        complete([], model="scripted", transport=status, base_url="https://models.example/v1")
    assert "do-not-leak-xyz" not in str(status_error.value)
    assert str(status_error.value) == "status 500"

    missing = _Scripted(200, b'{"secret_body":"do-not-leak-xyz"}')
    with pytest.raises(LlmError) as missing_error:
        complete([], model="scripted", transport=missing, base_url="https://models.example/v1")
    assert "do-not-leak-xyz" not in str(missing_error.value)

    broken = _Scripted(200, b"", explode=True)
    with pytest.raises(LlmError) as transport_error:
        complete([], model="scripted", transport=broken, base_url="https://models.example/v1")
    assert str(transport_error.value) == "transport"
    assert "do-not-leak-xyz" not in str(transport_error.value)


def test_import_does_not_read_env() -> None:
    source = inspect.getsource(llm)
    assert "load_settings" not in source
    assert "dotenv" not in source
    assert "httpx" not in source

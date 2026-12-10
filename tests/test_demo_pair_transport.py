"""Recorded-mint transport for the demo pair. No network.

The dummy strings are not real secrets. This test does not call ``main``.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

from proofline.canonical import loads

_ROOT = Path(__file__).resolve().parents[1]
_SECRET = "test-key-not-real"


def _load() -> ModuleType:
    path = _ROOT / "scripts" / "demo_pair.py"
    spec = importlib.util.spec_from_file_location("proofline_demo_pair_script", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("demo pair script is missing")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_recorded_transport_drops_the_request_header() -> None:
    module = _load()
    source = (_ROOT / "scripts" / "demo_pair.py").read_text(encoding="utf-8")
    assert "HttpxTransport" not in source
    assert "api.coingecko.com" not in source
    mint = module.recorded_mint(module.RECORDED)
    transport = module.RecordedMint(module.RECORDED, mint)
    assert _SECRET not in repr(transport)
    document = loads((module.RECORDED / f"{mint}-search.json").read_text(encoding="utf-8"))
    assert isinstance(document, dict)
    url_path = document["url_path"]
    assert isinstance(url_path, str)
    status, body = transport.send(
        "GET",
        "https://example.invalid/api/v3" + url_path,
        {"X-Dummy-Key": _SECRET},
        {"query": _SECRET},
    )
    assert status == 200
    assert _SECRET.encode() not in body
    assert _SECRET not in repr(vars(transport))


def test_chat_transport_repr_omits_the_dummy_key() -> None:
    module = _load()
    assert _SECRET not in repr(module.ChatTransport(_SECRET))


def test_dotenv_reader_keeps_only_llm_names(tmp_path: Path) -> None:
    path = tmp_path / ".env"
    coin_name = "COINGECKO_API_KEY"
    path.write_text(
        coin_name + "=" + _SECRET + "\n"
        "LLM_BASE_URL=https://example.invalid/v1\n"
        "LLM_MODEL=scripted-model\n"
        'LLM_API_KEY="bearer-token-not-real"\n',
        encoding="utf-8",
    )
    module = _load()
    found = module.read_llm_dotenv(path)
    assert found == {
        "LLM_BASE_URL": "https://example.invalid/v1",
        "LLM_MODEL": "scripted-model",
        "LLM_API_KEY": "bearer-token-not-real",
    }
    assert "test-key-not-real" not in found.values()


def test_process_env_wins_over_dotenv() -> None:
    module = _load()
    base, model, key = module.llm_settings(
        {
            "LLM_BASE_URL": "https://example.invalid/v1",
            "LLM_MODEL": "scripted-model",
            "LLM_API_KEY": "",
        },
        {
            "LLM_BASE_URL": "https://other.invalid/v1",
            "LLM_MODEL": "other-model",
            "LLM_API_KEY": "bearer-token-not-real",
        },
    )
    assert base == "https://example.invalid/v1"
    assert model == "scripted-model"
    assert key == "bearer-token-not-real"

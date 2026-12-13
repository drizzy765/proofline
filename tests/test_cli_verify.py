"""CLI exit codes. The command does not read the CoinGecko key."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from proofline.bundle import anchor_from_recorded_tx, attach_anchor
from proofline.cli import app
from proofline.solana.anchor import DEVNET_RPC
from proofline.solana.rpc import RpcError

_RUNNER = CliRunner()
_ROOT = Path(__file__).resolve().parents[1]
_BUNDLE = _ROOT / "tests" / "fixtures" / "solana" / "devnet-bundle.json"
_TX = _ROOT / "tests" / "fixtures" / "solana" / "devnet-memo-tx.json"


def test_offline_prints_unverified(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("COINGECKO_API_KEY", "test-key-not-real")
    result = _RUNNER.invoke(app, ["verify", str(_file(tmp_path)), "--offline"])
    assert result.exit_code == 2
    assert result.stdout.strip().splitlines()[-1] == "UNVERIFIED"
    assert "[ok]" in result.stdout
    assert "test-key-not-real" not in result.stdout


def test_json_prints_the_result(tmp_path: Path) -> None:
    result = _RUNNER.invoke(app, ["verify", str(_file(tmp_path)), "--offline", "--json"])
    payload = json.loads(result.stdout)
    assert result.exit_code == 2
    assert payload["status"] == "UNVERIFIED"
    assert [step["id"] for step in payload["steps"]] == ["V1", "V2", "V3", "V4", "V5"]


def test_rpc_option_overrides_the_cluster_url(tmp_path: Path, monkeypatch) -> None:
    seen: dict[str, str] = {}

    class _FakeRpc:
        def __init__(self, url: str, client: object = None, **kwargs: object) -> None:
            seen["url"] = url

        def call(self, method: str, params: list[object]) -> object:
            raise RpcError("rpc is unreachable")

        def close(self) -> None:
            return None

    monkeypatch.setattr("proofline.cli.HttpxRpc", _FakeRpc)
    result = _RUNNER.invoke(
        app,
        ["verify", str(_file(tmp_path)), "--cluster", "devnet", "--rpc", "http://127.0.0.1:9"],
    )
    assert seen["url"] == "http://127.0.0.1:9"
    assert result.exit_code == 2
    assert result.stdout.strip().splitlines()[-1] == "UNVERIFIED"


def test_devnet_cluster_uses_the_public_devnet_url(tmp_path: Path, monkeypatch) -> None:
    seen: dict[str, str] = {}

    class _FakeRpc:
        def __init__(self, url: str, client: object = None, **kwargs: object) -> None:
            seen["url"] = url

        def call(self, method: str, params: list[object]) -> object:
            raise RpcError("rpc is unreachable")

        def close(self) -> None:
            return None

    monkeypatch.setattr("proofline.cli.HttpxRpc", _FakeRpc)
    result = _RUNNER.invoke(app, ["verify", str(_file(tmp_path)), "--cluster", "devnet"])
    assert seen["url"] == DEVNET_RPC
    assert result.exit_code == 2
    assert result.stdout.strip().splitlines()[-1] == "UNVERIFIED"


def test_forward_slash_path_opens_the_bundle(tmp_path: Path) -> None:
    path = _file(tmp_path)
    posix = path.as_posix()
    result = _RUNNER.invoke(app, ["verify", posix, "--offline"])
    assert result.exit_code == 2
    assert result.stdout.strip().splitlines()[-1] == "UNVERIFIED"


def test_import_does_not_read_env(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("COINGECKO_API_KEY", "test-key-not-real")
    (tmp_path / ".env").write_text("COINGECKO_API_KEY=test-key-not-real\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    from proofline import cli

    text = Path(cli.__file__).read_text(encoding="utf-8")
    assert "load_dotenv" not in text
    assert "Settings(" not in text
    result = _RUNNER.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "test-key-not-real" not in result.stdout
    assert "COINGECKO_API_KEY" not in result.stdout


def _file(tmp_path: Path) -> Path:
    document = json.loads(_BUNDLE.read_text(encoding="utf-8"))
    tx = json.loads(_TX.read_text(encoding="utf-8"))
    if "anchor" not in document:
        document = attach_anchor(document, anchor_from_recorded_tx(tx))
    path = tmp_path / "bundle.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path

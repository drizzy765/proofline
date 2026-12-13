"""Write one demo-pair log from the recorded CoinGecko files.

The CoinGecko transport returns those files and drops request headers.
It does not open a CoinGecko socket. ``main`` is the only entry that calls
a model, and only when this file is run as a program. pytest must not call it.

Modes:

    .\\.venv\\Scripts\\python.exe scripts\\demo_pair.py proofline
    .\\.venv\\Scripts\\python.exe scripts\\demo_pair.py baseline

``LLM_BASE_URL``, ``LLM_MODEL``, and ``LLM_API_KEY`` are never printed.
An empty model key sends no Authorization header.
"""

from __future__ import annotations

import argparse
import os
import tempfile
import time
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

import httpx

from proofline.agent.baseline import run_baseline
from proofline.agent.demo_log import (
    DemoLogError,
    assert_no_secret,
    decimal_tokens,
    unbound_decimals,
    write_log,
)
from proofline.agent.llm import LlmError, complete
from proofline.agent.prompt_pack import pack_messages
from proofline.agent.prompts import EvidenceItem, baseline_messages
from proofline.agent.results import Blocked
from proofline.agent.runner import MAX_ATTEMPTS, run_memo
from proofline.canonical import canonical_json, loads
from proofline.claims.models import Memo
from proofline.coingecko.catalog import load_catalog
from proofline.coingecko.client import call
from proofline.coingecko.record import mint_calls
from proofline.config import ConfigError, Settings, load_settings
from proofline.ledger.models import Subject
from proofline.ledger.store import Ledger
from proofline.verifier.tolerances import load_tolerances

ROOT = Path(__file__).resolve().parents[1]
RECORDED = ROOT / "tests" / "fixtures" / "recorded"
_LOG_DIR = ROOT / "logs" / "demo"
_LLM_NAMES = ("LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY")
_RUN_ID = "demo-pair"
_PROVIDER = "openai-compatible"


class DemoPairError(Exception):
    """A recorded file or a replay step cannot be used. The message has no secret."""


class ModelCallError(Exception):
    """The chat host did not return content. The runner must not treat this as a block."""


class RecordedMint:
    """Replay one recorded mint. Request headers and query strings are not stored."""

    def __init__(self, recorded_dir: Path, mint: str) -> None:
        self._by_path: dict[str, bytes] = {}
        for endpoint_key, _path_params, _query in mint_calls(mint):
            document = _document(recorded_dir, mint, endpoint_key)
            url_path = document.get("url_path")
            if not isinstance(url_path, str) or "body" not in document:
                raise DemoPairError("recorded file is missing")
            self._by_path[url_path] = canonical_json(document["body"])

    def send(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        query: dict[str, str],
    ) -> tuple[int, bytes]:
        """Return the recorded body for ``url``. ``headers`` and ``query`` are ignored."""
        marker = "/api/v3"
        if marker not in url:
            raise RuntimeError("unexpected path")
        body = self._by_path.get(url.split(marker, 1)[1])
        if body is None:
            raise RuntimeError("unexpected path")
        return 200, body

    def __repr__(self) -> str:
        return "RecordedMint()"

    def __str__(self) -> str:
        return "RecordedMint()"


class ChatTransport:
    """One chat-completions POST. ``repr`` does not include the API key."""

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key

    def send(self, method: str, url: str, body: bytes) -> tuple[int, bytes]:
        """POST ``body``. A non-empty key is sent only as ``Authorization: Bearer``."""
        headers = {"content-type": "application/json"}
        if self._api_key != "":
            headers["Authorization"] = "Bearer " + self._api_key
        timeout = httpx.Timeout(60.0)
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            response = client.request(method, url, headers=headers, content=body)
        return response.status_code, response.content

    def __repr__(self) -> str:
        return "ChatTransport()"

    def __str__(self) -> str:
        return "ChatTransport()"


def recorded_mint(recorded_dir: Path) -> str:
    """Return the mint from the single ``*-search.json`` file in ``recorded_dir``."""
    matches = sorted(
        path
        for path in recorded_dir.glob("*-search.json")
        if path.is_file() and not path.name.startswith("ticker-")
    )
    if len(matches) != 1:
        raise DemoPairError("recorded search file is missing")
    suffix = "-search.json"
    mint = matches[0].name[: -len(suffix)]
    if mint == "":
        raise DemoPairError("recorded search file is missing")
    return mint


def read_llm_dotenv(path: Path) -> dict[str, str]:
    """Return only ``LLM_BASE_URL``, ``LLM_MODEL``, and ``LLM_API_KEY``.

    Every other name in the file is ignored. A missing file returns an empty dict.
    """
    if not path.is_file():
        return {}
    found: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped == "" or stripped.startswith("#"):
            continue
        if stripped.startswith("export "):
            stripped = stripped[len("export ") :].strip()
        if "=" not in stripped:
            continue
        name, value = stripped.split("=", 1)
        name = name.strip()
        if name not in _LLM_NAMES:
            continue
        found[name] = _unquote(value.strip())
    return found


def llm_settings(env: Mapping[str, str], dotenv: Mapping[str, str]) -> tuple[str, str, str]:
    """Process environment wins. An empty process value falls back to ``dotenv``."""

    def pick(name: str) -> str:
        raw = env.get(name, "")
        if raw.strip() != "":
            return raw.strip()
        return dotenv.get(name, "").strip()

    return pick("LLM_BASE_URL"), pick("LLM_MODEL"), pick("LLM_API_KEY")


def main(argv: list[str] | None = None) -> int:
    """Write one log. Returns 2 when the model host is not configured."""
    parser = argparse.ArgumentParser(
        description="Write one demo-pair log from recorded CoinGecko files."
    )
    parser.add_argument("mode", choices=("proofline", "baseline"))
    args = parser.parse_args(argv)
    base_url, model, api_key = llm_settings(os.environ, read_llm_dotenv(ROOT / ".env"))
    if base_url == "" or model == "":
        print("LLM_BASE_URL or LLM_MODEL is empty")
        return 2
    try:
        settings = load_settings(_env_file=ROOT / ".env")
    except ConfigError:
        print("CoinGecko settings are missing")
        return 1
    try:
        if args.mode == "proofline":
            return _proofline(settings, base_url, model, api_key)
        return _baseline(settings, base_url, model, api_key)
    except ModelCallError:
        print("model call failed")
        return 1
    except DemoPairError:
        print("recorded files are missing")
        return 1


def _proofline(settings: Settings, base_url: str, model: str, api_key: str) -> int:
    mint = recorded_mint(RECORDED)
    firewall_now = _recorded_now(RECORDED, mint)
    started_at = _stamp(datetime.now(UTC))
    transport = RecordedMint(RECORDED, mint)
    chat = ChatTransport(api_key)
    secrets = _secrets(settings, api_key)
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Ledger(Path(tmp) / "demo.sqlite")

        attempt = 0

        def drafter(messages: list[dict[str, str]]) -> str:
            nonlocal attempt
            if attempt > 0:
                time.sleep(65)
            attempt += 1
            return _complete(
                messages, model=model, transport=chat, base_url=base_url, secrets=secrets
            )

        result = run_memo(
            mint,
            kind="solana_mint",
            model=model,
            provider=_PROVIDER,
            run_id=_RUN_ID,
            ledger=ledger,
            settings=settings,
            now=firewall_now,
            transport=transport,
            drafter=drafter,
            catalog=load_catalog(),
            tolerances=load_tolerances(),
        )
        receipts = _receipt_rows(ledger)
    record: dict[str, object] = {
        "system": "proofline",
        "model": model,
        "started_at": started_at,
        "receipts": receipts,
    }
    if isinstance(result, Memo):
        record["outcome"] = "memo"
        label = "memo"
    elif isinstance(result, Blocked):
        record["outcome"] = "blocked"
        record["rule"] = result.rule
        record["attempts"] = MAX_ATTEMPTS
        label = "blocked " + result.rule
    else:
        print("memo run did not finish")
        return 1
    status = _publish(_LOG_DIR / "proofline.jsonl", record, secrets)
    if status != 0:
        return status
    print("wrote logs/demo/proofline.jsonl " + label)
    return 0


def _baseline(settings: Settings, base_url: str, model: str, api_key: str) -> int:
    mint = recorded_mint(RECORDED)
    firewall_now = _recorded_now(RECORDED, mint)
    started_at = _stamp(datetime.now(UTC))
    transport = RecordedMint(RECORDED, mint)
    chat = ChatTransport(api_key)
    secrets = _secrets(settings, api_key)
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Ledger(Path(tmp) / "demo.sqlite")
        evidence = _replay(mint, ledger, settings, firewall_now, transport)
        receipts = _receipt_rows(ledger)
    text = run_baseline(
        _complete(
            baseline_messages(evidence, secret=settings.coingecko_api_key_value()),
            model=model,
            transport=chat,
            base_url=base_url,
            secrets=secrets,
        )
    )
    known: set[str] = set()
    for item in evidence:
        known.update(decimal_tokens(item.body_json))
    if not unbound_decimals(text, known):
        print("baseline did not state an unbound decimal")
        return 1
    status = _publish(
        _LOG_DIR / "baseline.jsonl",
        {
            "system": "baseline",
            "model": model,
            "started_at": started_at,
            "receipts": receipts,
            "text": text,
        },
        secrets,
    )
    if status != 0:
        return status
    print("wrote logs/demo/baseline.jsonl")
    return 0


def _replay(
    mint: str,
    ledger: Ledger,
    settings: Settings,
    now: datetime,
    transport: RecordedMint,
) -> list[EvidenceItem]:
    subject = Subject(type="solana_mint", id=mint)
    items: list[EvidenceItem] = []
    for endpoint_key, path_params, query in mint_calls(mint):
        receipt = call(
            endpoint_key,
            path_params=path_params,
            query=query,
            subject=subject,
            run_id=_RUN_ID,
            ledger=ledger,
            settings=settings,
            now=now,
            transport=transport,
            sleeper=_refuse_sleep,
        )
        items.append(
            EvidenceItem(
                receipt_id=receipt.receipt_id,
                endpoint_key=receipt.endpoint_key,
                body_json=ledger.get_body(receipt.response_sha256),
            )
        )
    return items


def _complete(
    messages: list[dict[str, str]],
    *,
    model: str,
    transport: ChatTransport,
    base_url: str,
    secrets: list[str],
) -> str:
    cleaned: list[dict[str, str]] = []
    for message in pack_messages(messages):
        content = message["content"]
        for secret in secrets:
            if secret != "":
                content = content.replace(secret, "")
        cleaned.append({"role": message["role"], "content": content})
    try:
        return complete(cleaned, model=model, transport=transport, base_url=base_url)
    except LlmError:
        raise ModelCallError("model call failed") from None


def _publish(path: Path, record: Mapping[str, object], secrets: list[str]) -> int:
    temporary = path.with_name(path.name + ".tmp")
    temporary.unlink(missing_ok=True)
    try:
        write_log(temporary, record)
        assert_no_secret(temporary, secrets)
    except DemoLogError as exc:
        temporary.unlink(missing_ok=True)
        if exc.args == ("log contains a secret",):
            print("log contained a secret")
        else:
            print("log record is not valid")
        return 1
    temporary.replace(path)
    return 0


def _receipt_rows(ledger: Ledger) -> list[dict[str, str]]:
    return [
        {"receipt_id": receipt.receipt_id, "endpoint_key": receipt.endpoint_key}
        for receipt in ledger.list_run(_RUN_ID)
    ]


def _secrets(settings: Settings, api_key: str) -> list[str]:
    values = [settings.coingecko_api_key_value()]
    if api_key != "":
        values.append(api_key)
    return values


def _recorded_now(recorded_dir: Path, mint: str) -> datetime:
    stamp = _document(recorded_dir, mint, "search").get("recorded_at")
    if not isinstance(stamp, str):
        raise DemoPairError("recorded time is missing")
    try:
        parsed = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        raise DemoPairError("recorded time is missing") from None
    return parsed.replace(tzinfo=UTC)


def _document(recorded_dir: Path, mint: str, endpoint_key: str) -> Mapping[str, object]:
    path = recorded_dir / f"{mint}-{endpoint_key}.json"
    if not path.is_file():
        raise DemoPairError("recorded file is missing")
    parsed = loads(path.read_text(encoding="utf-8"))
    if not isinstance(parsed, dict):
        raise DemoPairError("recorded file is missing")
    return parsed


def _stamp(now: datetime) -> str:
    return now.astimezone(UTC).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


def _refuse_sleep(_delay: float) -> None:
    raise DemoPairError("retry sleep is not used")


if __name__ == "__main__":
    raise SystemExit(main())

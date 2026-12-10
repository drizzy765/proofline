"""Memo runner against recorded files and a fake model. No network."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path

import pytest

from proofline.agent.prompts import draft_messages
from proofline.agent.results import Ambiguous, Unresolved
from proofline.agent.runner import RunInputError, run_memo
from proofline.canonical import canonical_json, loads
from proofline.claims.assemble import assemble_recorded_memo
from proofline.claims.models import LINE_IDS, Memo
from proofline.coingecko.catalog import load_catalog
from proofline.coingecko.record import mint_calls
from proofline.config import load_settings
from proofline.ledger.store import Ledger
from proofline.verifier.tolerances import load_tolerances

_ROOT = Path(__file__).resolve().parents[1]
_RECORDED = _ROOT / "tests" / "fixtures" / "recorded"
_SYNTHETIC = _ROOT / "tests" / "fixtures" / "synthetic"
_MINT = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
_RUN = "agent-run"
_NOW = datetime(2026, 12, 5, 13, 24, 50, tzinfo=UTC)
_FAKE_KEY = "test-key-not-real"
_MODEL = "scripted-model"


class _Drafter:
    def __init__(self, payloads: list[dict[str, object]]) -> None:
        self._payloads = list(payloads)
        self.prompts: list[list[dict[str, str]]] = []

    def __call__(self, messages: list[dict[str, str]]) -> str:
        self.prompts.append(messages)
        return canonical_json(self._payloads.pop(0)).decode("utf-8")


class _RecordedMint:
    def __init__(self) -> None:
        self.paths: list[str] = []
        self._by_path: dict[str, bytes] = {}
        for endpoint_key, _path_params, _query in mint_calls(_MINT):
            document = loads(
                (_RECORDED / f"{_MINT}-{endpoint_key}.json").read_text(encoding="utf-8")
            )
            assert isinstance(document, dict)
            path = document["url_path"]
            body = document["body"]
            assert isinstance(path, str)
            self._by_path[path] = canonical_json(body)

    def send(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        query: dict[str, str],
    ) -> tuple[int, bytes]:
        path = url.split("/api/v3", 1)[1]
        self.paths.append(path)
        if path not in self._by_path:
            raise RuntimeError("unexpected path")
        return 200, self._by_path[path]


class _SearchOnly:
    def __init__(self, body: dict[str, object] | None, *, fail: bool = False) -> None:
        self.body = body
        self.fail = fail
        self.paths: list[str] = []

    def send(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        query: dict[str, str],
    ) -> tuple[int, bytes]:
        path = url.split("/api/v3", 1)[1]
        self.paths.append(path)
        if path != "/search":
            raise RuntimeError("unexpected path")
        if self.fail:
            raise RuntimeError("down")
        assert self.body is not None
        return 200, canonical_json(self.body)


def _settings():
    values = {"coingecko_plan": "analyst"}
    values["coingecko_api_key"] = _FAKE_KEY
    return load_settings(_env_file=None, **values)


def _draft(tmp_path: Path) -> dict[str, object]:
    assembled = assemble_recorded_memo(
        _RECORDED,
        Ledger(tmp_path / "assemble.sqlite"),
        load_catalog(),
        mint=_MINT,
        run_id=_RUN,
    )
    dumped = assembled.memo.model_dump(mode="json")
    return {
        "lines": dumped["lines"],
        "claims": dumped["claims"],
        "entities": dumped["entities"],
        "unavailable": dumped["unavailable"],
        "model": {"name": "other-model", "provider": "elsewhere"},
    }


def _flip_price(payload: dict[str, object]) -> dict[str, object]:
    flipped = loads(canonical_json(payload).decode("utf-8"))
    assert isinstance(flipped, dict)
    claims = flipped["claims"]
    assert isinstance(claims, list)
    for claim in claims:
        assert isinstance(claim, dict)
        if claim.get("metric") == "price_usd":
            value = claim["value"]
            assert isinstance(value, str)
            claim["value"] = _flip_last_digit(value)
    return flipped


def _flip_last_digit(value: str) -> str:
    chars = list(value)
    for index in range(len(chars) - 1, -1, -1):
        if chars[index].isdigit():
            chars[index] = "0" if chars[index] != "0" else "1"
            return "".join(chars)
    raise AssertionError("value has no digit")


def _run(tmp_path: Path, drafter: _Drafter, transport: _RecordedMint):
    return run_memo(
        _MINT,
        kind="solana_mint",
        model=_MODEL,
        provider="test",
        run_id=_RUN,
        ledger=Ledger(tmp_path / "runner.sqlite"),
        settings=_settings(),
        now=_NOW,
        transport=transport,
        drafter=drafter,
        catalog=load_catalog(),
        tolerances=load_tolerances(),
    )


def test_recorded_mint_passes_and_keeps_the_injected_model(tmp_path: Path) -> None:
    payload = _draft(tmp_path)
    drafter = _Drafter([payload])
    transport = _RecordedMint()

    result = _run(tmp_path, drafter, transport)

    assert isinstance(result, Memo)
    assert result.resolution.status == "mint_given"
    assert [line.line_id for line in result.lines] == list(LINE_IDS)
    assert result.model.name == _MODEL
    assert result.model.provider == "test"
    assert len(transport.paths) == 5
    assert len(drafter.prompts) == 1
    blob = str(drafter.prompts)
    assert _FAKE_KEY not in blob


def test_bad_draft_blocks_after_three_attempts(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    payload = _flip_price(_draft(tmp_path))
    original = _draft(tmp_path)
    changed = ""
    source_claims = original["claims"]
    flipped_claims = payload["claims"]
    assert isinstance(source_claims, list)
    assert isinstance(flipped_claims, list)
    for source, flipped in zip(source_claims, flipped_claims, strict=True):
        assert isinstance(source, dict)
        assert isinstance(flipped, dict)
        if source.get("metric") == "price_usd":
            assert isinstance(source["value"], str)
            assert isinstance(flipped["value"], str)
            changed = flipped["value"]
            original_value = source["value"]
            break
    else:
        raise AssertionError("price claim missing")
    drafter = _Drafter([payload, payload, payload])
    caplog.set_level(logging.INFO, logger="proofline.agent.runner")

    result = _run(tmp_path, drafter, _RecordedMint())

    assert not isinstance(result, Memo)
    assert result.rule == "FW-05"
    assert result.claim_id == "c1"
    assert len(drafter.prompts) == 3
    assert "FW-05" in caplog.text
    assert "attempt=1" in caplog.text
    assert original_value not in caplog.text
    assert changed not in caplog.text
    assert _FAKE_KEY not in caplog.text


def test_second_attempt_can_pass(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    good = _draft(tmp_path)
    bad = _flip_price(good)
    drafter = _Drafter([bad, good])
    caplog.set_level(logging.INFO, logger="proofline.agent.runner")

    result = _run(tmp_path, drafter, _RecordedMint())

    assert isinstance(result, Memo)
    assert len(drafter.prompts) == 2
    assert "FW-05" in caplog.text
    assert "attempt=1" in caplog.text


def test_invalid_mint_calls_nothing(tmp_path: Path) -> None:
    drafter = _Drafter([])
    transport = _RecordedMint()

    with pytest.raises(RunInputError):
        run_memo(
            "not-a-mint",
            kind="solana_mint",
            model=_MODEL,
            provider="test",
            run_id=_RUN,
            ledger=Ledger(tmp_path / "runner.sqlite"),
            settings=_settings(),
            now=_NOW,
            transport=transport,
            drafter=drafter,
            catalog=load_catalog(),
            tolerances=load_tolerances(),
        )

    assert transport.paths == []
    assert drafter.prompts == []


def test_two_coins_stop_before_the_model(tmp_path: Path) -> None:
    body = _synthetic_body("search-two.json")
    transport = _SearchOnly(body)

    result = _ticker(tmp_path, "ALP", transport, _boom)

    assert isinstance(result, Ambiguous)
    assert [item.name for item in result.candidates] == ["Alpha", "Beta"]
    assert transport.paths == ["/search"]
    assert "424242" not in str(result.model_dump(mode="json"))


def test_one_coin_and_empty_search_are_unresolved(tmp_path: Path) -> None:
    one = _ticker(tmp_path / "one", "ALP", _SearchOnly(_synthetic_body("search-one.json")), _boom)
    empty = _ticker(
        tmp_path / "empty", "ALP", _SearchOnly(_synthetic_body("search-empty.json")), _boom
    )

    assert isinstance(one, Unresolved)
    assert isinstance(empty, Unresolved)


def test_search_failure_is_unresolved(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path / "runner.sqlite")
    result = run_memo(
        "ALP",
        kind="ticker",
        model=_MODEL,
        provider="test",
        run_id=_RUN,
        ledger=ledger,
        settings=_settings(),
        now=_NOW,
        transport=_SearchOnly(None, fail=True),
        drafter=_boom,
        catalog=load_catalog(),
        tolerances=load_tolerances(),
    )

    assert isinstance(result, Unresolved)
    receipts = ledger.list_run(_RUN)
    assert len(receipts) == 1
    assert receipts[0].endpoint_key == "search"
    assert receipts[0].error == "request failed"
    assert receipts[0].subject.type == "coingecko_id"
    assert receipts[0].subject.id == "search"


def _ticker(tmp_path: Path, raw: str, transport: _SearchOnly, drafter):
    tmp_path.mkdir(parents=True, exist_ok=True)
    return run_memo(
        raw,
        kind="ticker",
        model=_MODEL,
        provider="test",
        run_id=_RUN,
        ledger=Ledger(tmp_path / "runner.sqlite"),
        settings=_settings(),
        now=_NOW,
        transport=transport,
        drafter=drafter,
        catalog=load_catalog(),
        tolerances=load_tolerances(),
    )


def _synthetic_body(name: str) -> dict[str, object]:
    document = loads((_SYNTHETIC / name).read_text(encoding="utf-8"))
    assert isinstance(document, dict)
    assert document["label"] == "synthetic"
    body = document["body"]
    assert isinstance(body, dict)
    return body


def _boom(_messages: list[dict[str, str]]) -> str:
    raise AssertionError("model was called")


def test_prompt_helper_is_used_for_the_envelope() -> None:
    messages = draft_messages([])
    assert messages[0]["role"] == "system"
    assert "price_usd" in messages[0]["content"]

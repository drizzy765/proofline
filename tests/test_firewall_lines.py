"""Line rules FW-02, FW-11, FW-13, FW-14, and FW-15."""

from __future__ import annotations

from proofline.claims.models import UNAVAILABLE_TEXT
from proofline.firewall.engine import check
from proofline.firewall.rules import duplicate_values
from tests.memo_factory import make_world


def _ids(result) -> set[str]:
    return {item.rule for item in result.violations}


def test_clean_memo_passes_with_an_unused_input_warning(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)

    result = check(memo, ledger, catalog, tolerances, now)

    assert result.ok is True
    assert result.violations == []
    assert "c6" in result.warnings


def test_missing_placeholder_is_fw02(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)
    payload = memo.model_dump(mode="json", by_alias=True)
    payload["lines"][0]["claim_id"] = "c9"

    result = check(payload, ledger, catalog, tolerances, now)

    assert "FW-02" in _ids(result)


def test_duplicate_display_values_are_fw02() -> None:
    found = duplicate_values(["1.00", "2.00"], "c1")

    assert [item.rule for item in found] == ["FW-02"]
    assert duplicate_values(["1.00", "1.00"], "c1") == []


def test_changed_unavailable_sentence_is_fw11(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)
    payload = memo.model_dump(mode="json", by_alias=True)
    payload["lines"][0] = {"line_id": "price_usd", "status": "unavailable"}
    payload["claims"] = [claim for claim in payload["claims"] if claim["claim_id"] != "c1"]
    payload["unavailable"] = [{"line_id": "price_usd", "text": UNAVAILABLE_TEXT + "."}]

    result = check(payload, ledger, catalog, tolerances, now)

    assert "FW-11" in _ids(result)
    assert result.ok is False


def test_supplied_display_text_is_fw13(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)

    result = check(memo, ledger, catalog, tolerances, now, rendered="Price 1")

    assert "FW-13" in _ids(result)


def test_schema_failures_are_fw14(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)
    extra = memo.model_dump(mode="json", by_alias=True)
    extra["note"] = "no"
    duplicate = memo.model_dump(mode="json", by_alias=True)
    duplicate["claims"].append(dict(duplicate["claims"][0]))
    scientific = memo.model_dump(mode="json", by_alias=True)
    scientific["claims"][0]["value"] = "1e2"
    ambiguous = {
        "schema": "proofline.memo/v1",
        "report_id": "report-1",
        "run_id": "run-1",
        "created_at": "2026-12-05T00:00:00Z",
        "input": {"kind": "ticker", "raw": "BONK"},
        "resolution": {"status": "ambiguous"},
        "subject": None,
        "model": {"name": "hand-built", "provider": "proofline"},
        "lines": [],
        "claims": [memo.model_dump(mode="json", by_alias=True)["claims"][0]],
        "entities": [],
    }

    for payload in (extra, duplicate, scientific, ambiguous):
        result = check(payload, ledger, catalog, tolerances, now)
        assert result.violations[0].rule == "FW-14"
        assert result.ok is False


def test_reordered_lines_are_fw15(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)
    payload = memo.model_dump(mode="json", by_alias=True)
    payload["lines"][0], payload["lines"][1] = payload["lines"][1], payload["lines"][0]

    result = check(payload, ledger, catalog, tolerances, now)

    assert "FW-15" in _ids(result)


def test_wrong_line_metric_is_fw15(tmp_path) -> None:
    memo, ledger, catalog, tolerances, now = make_world(tmp_path)
    payload = memo.model_dump(mode="json", by_alias=True)
    payload["lines"][0]["claim_id"] = "c2"

    result = check(payload, ledger, catalog, tolerances, now)

    assert "FW-15" in _ids(result)

"""The package layout exists and the env example holds no key."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED = (
    "src/proofline/__init__.py",
    "src/proofline/config.py",
    "src/proofline/canonical.py",
    "src/proofline/cli.py",
    "src/proofline/ledger/models.py",
    "src/proofline/ledger/store.py",
    "src/proofline/ledger/export.py",
    "src/proofline/coingecko/client.py",
    "src/proofline/coingecko/mcp_client.py",
    "src/proofline/coingecko/endpoints.py",
    "src/proofline/coingecko/catalog.py",
    "src/proofline/claims/models.py",
    "src/proofline/claims/calc.py",
    "src/proofline/firewall/scanner.py",
    "src/proofline/firewall/binding.py",
    "src/proofline/firewall/rules.py",
    "src/proofline/firewall/engine.py",
    "src/proofline/verifier/verify.py",
    "src/proofline/verifier/drift.py",
    "src/proofline/verifier/tolerances.py",
    "src/proofline/solana/anchor.py",
    "src/proofline/solana/readback.py",
    "src/proofline/solana/keys.py",
    "src/proofline/agent/runner.py",
    "src/proofline/agent/prompts.py",
    "src/proofline/agent/llm.py",
    "src/proofline/agent/baseline.py",
    "src/proofline/api/app.py",
    "src/proofline/api/routes_reports.py",
    "src/proofline/api/routes_proof.py",
    "src/proofline/bench/runner.py",
    "src/proofline/bench/metrics.py",
    "src/proofline/bench/report.py",
    "src/proofline/bench/mutate.py",
    "data/field_catalog.yaml",
    "data/tolerances.yaml",
    ".env.example",
)

FORBIDDEN = (
    "src/proofline/guard",
    "src/proofline/mcp_server",
    "bench/cases/holdout.sealed.json",
)


def test_layout_files_exist() -> None:
    missing = [path for path in REQUIRED if not (ROOT / path).is_file()]
    assert missing == []


def test_long_tail_cuts_are_absent() -> None:
    present = [path for path in FORBIDDEN if (ROOT / path).exists()]
    assert present == []


def test_env_example_has_empty_key() -> None:
    lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    keys = [line for line in lines if line.startswith("COINGECKO_API_KEY=")]
    assert keys == ["COINGECKO_API_KEY="]


def test_field_catalog_has_no_entries() -> None:
    text = (ROOT / "data" / "field_catalog.yaml").read_text(encoding="utf-8")
    assert "entries: []" in text

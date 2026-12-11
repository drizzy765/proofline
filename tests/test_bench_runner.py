"""Bench runner writes logs under a temp root. No CoinGecko key."""

from __future__ import annotations

import json

from proofline.bench.metrics import from_run_dir
from proofline.bench.runner import run_bench
from proofline.paths import PROTECTED_BUNDLE, ROOT


def test_bench_writes_hashed_logs(tmp_path) -> None:
    before = (ROOT / "examples" / "bundles" / PROTECTED_BUNDLE).read_bytes()
    run_dir = run_bench(tmp_path)
    assert (run_dir / "manifest.json").is_file()
    assert (run_dir / "cases.jsonl").is_file()
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["case_count"] == 4
    for name, digest in manifest["files"].items():
        if name == "manifest.json":
            continue
        assert (run_dir / name).is_file()
        assert isinstance(digest, str)
        assert len(digest) == 64
    metrics = from_run_dir(run_dir)
    assert metrics["proofline_allowed"] == 1
    assert "FW-14" in metrics["blocked_rules"]
    assert metrics["baseline_cases"] == 1
    assert (ROOT / "examples" / "bundles" / PROTECTED_BUNDLE).read_bytes() == before

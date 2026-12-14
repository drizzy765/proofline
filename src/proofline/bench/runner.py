"""Write raw logs and a manifest under ``bench/runs/<run_id>/``.

The runner does not hand-edit files. It records the recorded-mint replay, the
saved demo-pair logs, and a one-digit tamper of the judge bundle.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from proofline.api.tamper import tamper_copy
from proofline.canonical import sha256_hex
from proofline.paths import ROOT
from proofline.report_run import run_report
from proofline.verifier.verify import verify as verify_bundle

_DEMO_PROOF = ROOT / "logs" / "demo" / "proofline.jsonl"
_DEMO_BASE = ROOT / "logs" / "demo" / "baseline.jsonl"
_JUDGE = ROOT / "examples" / "bundles" / "bonk-2026-12-05.json"


class BenchError(Exception):
    """The run directory could not be written."""


def run_bench(root: Path | None = None) -> Path:
    """Create one run directory with logs and a hashed manifest."""
    base = ROOT if root is None else root
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    run_dir = base / "bench" / "runs" / stamp
    run_dir.mkdir(parents=True, exist_ok=False)
    cases: list[dict[str, object]] = []
    cases.append(_replay_case(run_dir))
    cases.append(_demo_case(run_dir, "proofline", _DEMO_PROOF))
    cases.append(_demo_case(run_dir, "baseline", _DEMO_BASE))
    cases.append(_tamper_case(run_dir))
    (run_dir / "cases.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in cases),
        encoding="utf-8",
    )
    files = {
        path.name: sha256_hex(path.read_bytes())
        for path in sorted(run_dir.iterdir())
        if path.is_file()
    }
    manifest = {"run_id": stamp, "files": files, "case_count": len(cases)}
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    files["manifest.json"] = sha256_hex((run_dir / "manifest.json").read_bytes())
    (run_dir / "manifest.json").write_text(
        json.dumps({"run_id": stamp, "files": files, "case_count": len(cases)}, indent=2)
        + "\n",
        encoding="utf-8",
    )
    return run_dir


def _replay_case(run_dir: Path) -> dict[str, object]:
    from proofline.paths import RECORDED_MINT

    out = run_dir / "replay.json"
    outcome = run_report(
        RECORDED_MINT,
        kind="solana_mint",
        replay=True,
        out=out,
        do_anchor=False,
    )
    return {
        "case_id": "OK-replay",
        "system": "proofline",
        "kind": "recorded_replay",
        "verdict": outcome.kind,
        "report_id": outcome.report_id,
    }


def _demo_case(run_dir: Path, system: str, source: Path) -> dict[str, object]:
    text = source.read_text(encoding="utf-8")
    target = run_dir / f"demo-{system}.jsonl"
    target.write_text(text, encoding="utf-8")
    line = json.loads(text.splitlines()[0])
    return {
        "case_id": f"DEMO-{system}",
        "system": system,
        "kind": "live_model",
        "verdict": line.get("outcome") or "text",
        "rule": line.get("rule"),
        "log": target.name,
    }


def _tamper_case(run_dir: Path) -> dict[str, object]:
    document = json.loads(_JUDGE.read_text(encoding="utf-8"))
    copied = tamper_copy(document)
    path = run_dir / "tampered.json"
    path.write_text(json.dumps(copied), encoding="utf-8")
    result = verify_bundle(copied, None, offline=True)
    return {
        "case_id": "TMP-digit",
        "system": "proofline",
        "kind": "mutation",
        "verdict": result.status,
        "log": path.name,
    }

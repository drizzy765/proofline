"""Local run records. Files under this directory are written by the runner.

The directory is gitignored. It is not ``examples/bundles`` and not ``bench/runs``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from proofline.canonical import canonical_json
from proofline.claims.models import Candidate
from proofline.ledger.store import Ledger

_ID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


class RunNotFound(Exception):
    """No run file uses this id."""


class BlockItem(BaseModel):
    """One firewall failure, plus the receipt field when the claim cites one."""

    model_config = ConfigDict(extra="forbid")

    rule: str
    claim_id: str | None = None
    detail: str
    metric: str | None = None
    claim_value: str | None = None
    receipt_id: str | None = None
    field_path: str | None = None
    receipt_value: str | None = None


class RunRecord(BaseModel):
    """One front-door run. Secrets are not fields on this model."""

    model_config = ConfigDict(extra="forbid")

    id: str
    query: str
    kind: Literal["solana_mint", "ticker"]
    replay: bool
    stage: Literal["fetching", "writing", "checking", "done"]
    stopped: Literal["fetching", "writing", "checking"] | None = None
    outcome: Literal["released", "blocked", "ambiguous", "unresolved", "error"] | None = None
    created_at: str
    recorded_at: str | None = None
    subject_id: str | None = None
    message: str | None = None
    label: str | None = None
    search_receipt_id: str | None = None
    candidates: list[Candidate] = Field(default_factory=list)
    blocks: list[BlockItem] = Field(default_factory=list)


class RunStore:
    """One folder per run, under ``root``."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def save(self, run: RunRecord) -> None:
        """Write ``run.json`` by replacing a temporary file."""
        folder = self._folder(run.id)
        folder.mkdir(parents=True, exist_ok=True)
        _replace(folder / "run.json", run.model_dump_json(indent=2) + "\n")

    def load(self, run_id: str) -> RunRecord:
        """Load one run. Raises ``RunNotFound`` when the id or the file is absent."""
        path = self._folder(run_id) / "run.json"
        if not path.is_file():
            raise RunNotFound(run_id)
        try:
            return RunRecord.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValidationError):
            raise RunNotFound(run_id) from None

    def list_runs(self) -> list[RunRecord]:
        """Newest ``created_at`` first. Unreadable folders are skipped."""
        if not self.root.is_dir():
            return []
        found: list[RunRecord] = []
        for folder in self.root.iterdir():
            path = folder / "run.json"
            if not path.is_file():
                continue
            try:
                found.append(RunRecord.model_validate_json(path.read_text(encoding="utf-8")))
            except (OSError, UnicodeError, ValidationError):
                continue
        found.sort(key=lambda run: (run.created_at, run.id), reverse=True)
        return found

    def ledger(self, run_id: str) -> Ledger:
        """Open the run's ledger, creating the folder when needed."""
        folder = self._folder(run_id)
        folder.mkdir(parents=True, exist_ok=True)
        return Ledger(folder / "ledger.sqlite")

    def write_canonical(self, run_id: str, name: str, document: object) -> None:
        """Write canonical JSON. Decimal values stay exact."""
        if "/" in name or "\\" in name or name.startswith("."):
            raise RunNotFound(run_id)
        folder = self._folder(run_id)
        folder.mkdir(parents=True, exist_ok=True)
        _replace(folder / name, canonical_json(document).decode("utf-8") + "\n")

    def write_document(self, run_id: str, name: str, document: dict[str, object]) -> None:
        """Write a JSON object next to the run. ``name`` is a file name, not a path."""
        if "/" in name or "\\" in name or name.startswith("."):
            raise RunNotFound(run_id)
        folder = self._folder(run_id)
        folder.mkdir(parents=True, exist_ok=True)
        _replace(folder / name, json.dumps(document, indent=2) + "\n")

    def read_document(self, run_id: str, name: str) -> dict[str, object]:
        """Read a JSON object written for this run."""
        if "/" in name or "\\" in name or name.startswith("."):
            raise RunNotFound(run_id)
        path = self._folder(run_id) / name
        if not path.is_file():
            raise RunNotFound(run_id)
        try:
            parsed = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            raise RunNotFound(run_id) from None
        if not isinstance(parsed, dict):
            raise RunNotFound(run_id)
        return parsed

    def _folder(self, run_id: str) -> Path:
        if _ID.fullmatch(run_id) is None:
            raise RunNotFound(run_id)
        return self.root / run_id


def default_runs_dir() -> Path:
    """Gitignored directory of front-door runs."""
    return Path(__file__).resolve().parents[3] / "data" / "runs"


def default_recorded_dir() -> Path:
    """Recorded CoinGecko files shipped with the tests."""
    return Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "recorded"


def _replace(path: Path, text: str) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)

"""Load ``data/tolerances.yaml``. Values stay the ones already in that file."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict

_ROOT = Path(__file__).resolve().parents[3]


class MetricTolerance(BaseModel):
    """Age and drift limits for one metric."""

    model_config = ConfigDict(extra="forbid")

    max_age_s: int
    drift_rel: str | None = None
    drift_abs: str | None = None
    drift: str | None = None
    drift_abs_unit: str | None = None
    applies_to: list[str] | None = None
    memo_line: bool | None = None


class ToleranceFile(BaseModel):
    """The on-disk tolerance document."""

    model_config = ConfigDict(extra="forbid")

    version: int
    metrics: dict[str, MetricTolerance]


def default_tolerances_path() -> Path:
    """Path to the repo tolerance file."""
    return _ROOT / "data" / "tolerances.yaml"


def load_tolerances(path: Path | None = None) -> dict[str, MetricTolerance]:
    """Return the metric table. Drift fields are loaded and not applied here."""
    import yaml

    tolerance_path = default_tolerances_path() if path is None else path
    loaded = yaml.safe_load(tolerance_path.read_text(encoding="utf-8"))
    document = ToleranceFile.model_validate(loaded)
    return document.metrics

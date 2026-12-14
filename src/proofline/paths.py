"""Filesystem helpers. Forward slashes work on Windows, macOS, and Linux."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUNDLES_DIR = ROOT / "examples" / "bundles"
RECORDED_DIR = ROOT / "tests" / "fixtures" / "recorded"
PROTECTED_BUNDLE = "bonk-2026-12-05.json"
RECORDED_MINT = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"


def fs_path(raw: str | Path) -> Path:
    """Build a path from ``/`` or native separators."""
    text = os.fspath(raw).replace("\\", "/")
    return Path(text)


def posix_display(path: Path) -> str:
    """Print a path with forward slashes for the verify command."""
    try:
        relative = path.resolve().relative_to(ROOT.resolve())
    except ValueError:
        relative = path
    return relative.as_posix()

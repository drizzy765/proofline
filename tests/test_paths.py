"""Forward-slash paths resolve on this OS."""

from __future__ import annotations

from pathlib import Path

from proofline.paths import ROOT, fs_path, posix_display


def test_fs_path_accepts_forward_slashes() -> None:
    relative = "examples/bundles/bonk-2026-12-05.json"
    path = fs_path(str(ROOT / relative).replace("\\", "/"))
    assert path.is_file()
    assert posix_display(path) == relative


def test_fs_path_accepts_native_separators(tmp_path: Path) -> None:
    nested = tmp_path / "a" / "b.json"
    nested.parent.mkdir()
    nested.write_text("{}", encoding="utf-8")
    assert fs_path(str(nested)).is_file()
    assert fs_path(nested.as_posix()).is_file()

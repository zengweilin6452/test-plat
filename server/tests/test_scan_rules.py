"""Shared file-scan exclusion rules without changing caller-specific behavior."""

from __future__ import annotations

from pathlib import Path

from app.domain import artifacts
from app.domain.scan_rules import SKIP_DIRS, SKIP_SUFFIXES
from app.integrations import discover


def test_artifact_and_discovery_use_the_same_exclusion_objects():
    assert artifacts.SKIP_DIRS is SKIP_DIRS
    assert artifacts.SKIP_SUFFIXES is SKIP_SUFFIXES
    assert discover.SKIP_DIRS is SKIP_DIRS
    assert discover.SKIP_SUFFIXES is SKIP_SUFFIXES
    assert not hasattr(artifacts, "_SKIP_DIRS")
    assert not hasattr(artifacts, "_SKIP_SUFFIXES")
    assert not hasattr(discover, "_SKIP_DIR_NAMES")
    assert not hasattr(discover, "_SKIP_SUFFIXES")


def test_shared_exclusions_preserve_distinct_hidden_file_behavior(tmp_path: Path):
    root = tmp_path / "source"
    root.mkdir()
    (root / "keep.py").write_text("pass\n", encoding="utf-8")
    (root / ".hidden").write_text("hidden\n", encoding="utf-8")
    (root / "skip.pyc").write_bytes(b"cache")
    (root / "skip.tmp").write_text("temp", encoding="utf-8")
    (root / ".pytest_cache").mkdir()
    (root / ".pytest_cache" / "cached.txt").write_text("cache", encoding="utf-8")
    (root / "__pycache__").mkdir()
    (root / "__pycache__" / "cached.py").write_text("cache", encoding="utf-8")

    artifact_keys = {item.relative_key for item in artifacts.scan_artifacts(root)}
    copied_keys = {relative for relative, _path, _stat in discover._iter_regular_files(root)}

    assert artifact_keys == {"keep.py"}
    assert copied_keys == {".hidden", "keep.py"}

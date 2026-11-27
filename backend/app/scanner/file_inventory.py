"""Bound file traversal and avoid symlinks, generated trees, binaries, and credential files."""

import os
from pathlib import Path

from app.core.config import get_settings

EXCLUDED = {".git", "node_modules", "dist", "build", "target", ".venv", "venv", "__pycache__",
            "coverage", "vendor", ".angular", ".cache", ".runtime", ".idea", ".next"}
SUFFIXES = {".json", ".py", ".ts", ".js", ".mjs", ".java", ".gradle", ".kts", ".xml", ".toml",
            ".txt", ".cfg", ".ini", ".yaml", ".yml", ".properties", ".md", ".conf"}


def inventory(root: Path) -> tuple[list[str], list[str]]:
    settings = get_settings()
    paths: list[str] = []
    warnings: set[str] = set()
    total = 0
    for current, directories, files in os.walk(root, followlinks=False):
        current_path = Path(current)
        directories[:] = sorted(name for name in directories if name not in EXCLUDED
                                and not (current_path / name).is_symlink())
        for name in sorted(files):
            path = current_path / name
            if path.is_symlink() or name.startswith(".env") or name in {"id_rsa", "id_ed25519", "credentials"}:
                continue
            if path.suffix.lower() not in SUFFIXES and name not in {"Dockerfile", "Makefile"}:
                continue
            if not path.resolve().is_relative_to(root.resolve()):
                continue
            size = path.stat().st_size
            if size > settings.max_file_size_kb * 1024:
                warnings.add("Oversized files were omitted from static analysis")
                continue
            total += size
            if total > settings.max_repo_size_mb * 1024 * 1024 or len(paths) >= settings.max_files_per_repo:
                warnings.add("Repository inventory limit reached; analysis has partial coverage")
                return paths, sorted(warnings)
            with path.open("rb") as stream:
                if b"\x00" in stream.read(4096):
                    continue
            paths.append(path.relative_to(root).as_posix())
    return paths, sorted(warnings)


def read_text(root: Path, relative: str) -> str:
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or path.is_symlink():
        raise ValueError("Unsafe source path")
    if path.stat().st_size > get_settings().max_file_size_kb * 1024:
        raise ValueError("Source file exceeds size limit")
    return path.read_text(encoding="utf-8", errors="replace")

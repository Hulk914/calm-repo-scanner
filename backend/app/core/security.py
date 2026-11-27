"""Canonical public origins and filesystem containment, shared by every entry point."""

import re
from pathlib import Path

REPOSITORY = re.compile(r"^(?:https://github\.com/)?([A-Za-z0-9][A-Za-z0-9_-]{0,38})/([A-Za-z0-9][A-Za-z0-9._-]{0,99})/?$")


def normalize_repository(value: str) -> tuple[str, str]:
    match = REPOSITORY.fullmatch(value.strip())
    if not match:
        raise ValueError("Use owner/repository or an https://github.com/owner/repository URL")
    owner, name = match.groups()
    if name.endswith(".git"):
        name = name[:-4]
    if not name or ".." in name:
        raise ValueError("Invalid GitHub repository name")
    identity = f"{owner}/{name}"
    return identity, f"https://github.com/{identity}.git"


def validate_ref(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    value = value.strip()
    if len(value) > 200 or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./-]*", value):
        raise ValueError("Invalid branch, tag, or commit reference")
    if ".." in value or "//" in value or value.endswith(("/", ".", ".lock")):
        raise ValueError("Invalid Git reference")
    return value


def contained(root: Path, relative: str) -> Path:
    candidate = (root / relative).resolve()
    if not candidate.is_relative_to(root.resolve()) or candidate == root.resolve():
        raise ValueError("Path escapes its registered workspace")
    return candidate

"""Atomic artifact writes and registered retrieval, always contained in one scan directory."""

import hashlib
import json
import mimetypes
from pathlib import Path
import re

from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import contained
from app.db.models import Artifact
from app.db.repositories import serialize
from app.db.session import session


def scan_directory(scan_id: str) -> Path:
    if not re.fullmatch(r"[a-f0-9-]{36}", scan_id):
        raise ValueError("Invalid scan identity")
    directory = contained(get_settings().artifact_storage_dir, scan_id)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def register_file(scan_id: str, filename: str, generator: str) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,150}", filename):
        raise ValueError("Invalid artifact filename")
    path = contained(scan_directory(scan_id), filename)
    payload = path.read_bytes()
    with session() as db, db.begin():
        record = db.scalar(select(Artifact).where(Artifact.scan_id == scan_id, Artifact.filename == filename))
        if record is None:
            record = Artifact(scan_id=scan_id, filename=filename)
            db.add(record)
        record.artifact_type = filename.rsplit(".", 1)[0]
        record.relative_path = f"{scan_id}/{filename}"
        record.content_type = mimetypes.guess_type(filename)[0] or "text/plain"
        record.sha256 = hashlib.sha256(payload).hexdigest()
        record.generator = generator
        db.flush()
        result = serialize(record)
    return result


def save_json(scan_id: str, filename: str, value, generator: str = "deterministic") -> dict:
    path = contained(scan_directory(scan_id), filename)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)
    return register_file(scan_id, filename, generator)


def save_text(scan_id: str, filename: str, value: str, generator: str) -> dict:
    path = contained(scan_directory(scan_id), filename)
    path.write_text(value, encoding="utf-8")
    return register_file(scan_id, filename, generator)


def list_artifacts(scan_id: str) -> list[dict]:
    with session() as db:
        return [serialize(row) for row in db.scalars(select(Artifact).where(Artifact.scan_id == scan_id).order_by(Artifact.filename))]


def artifact_path(scan_id: str, filename: str) -> tuple[Path, dict]:
    with session() as db:
        record = db.scalar(select(Artifact).where(Artifact.scan_id == scan_id, Artifact.filename == filename))
        if record is None:
            raise LookupError("Artifact not found")
        result = serialize(record)
    path = contained(get_settings().artifact_storage_dir, result["relative_path"])
    if not path.is_file() or path.is_symlink():
        raise LookupError("Artifact is unavailable")
    return path, result


def read_json(scan_id: str, filename: str):
    path, _ = artifact_path(scan_id, filename)
    return json.loads(path.read_text(encoding="utf-8"))

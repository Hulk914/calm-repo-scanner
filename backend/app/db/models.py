"""Small relational state; large machine-readable results live in registered artifacts."""

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import JSON, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def identifier() -> str:
    return str(uuid4())


class Scan(Base):
    __tablename__ = "scans"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=identifier)
    repository: Mapped[str] = mapped_column(String(300))
    repository_url: Mapped[str] = mapped_column(String(500))
    source_kind: Mapped[str] = mapped_column(String(20), default="GITHUB")
    requested_ref: Mapped[str | None] = mapped_column(String(200), nullable=True)
    resolved_commit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    architecture_profile: Mapped[str] = mapped_column(String(20), default="GENERAL")
    enable_ai: Mapped[bool] = mapped_column(default=False)
    status: Mapped[str] = mapped_column(String(40), default="QUEUED", index=True)
    stage: Mapped[str] = mapped_column(String(60), default="QUEUED")
    completed_stages: Mapped[list[str]] = mapped_column(JSON, default=list)
    skipped_stages: Mapped[list[str]] = mapped_column(JSON, default=list)
    message: Mapped[str] = mapped_column(Text, default="Waiting for a background worker")
    revision: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[str] = mapped_column(String(40), default=utcnow)
    updated_at: Mapped[str] = mapped_column(String(40), default=utcnow)
    started_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    completed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    warnings: Mapped[list[str]] = mapped_column(JSON, default=list)
    ai_status: Mapped[str] = mapped_column(String(40), default="NOT_CONFIGURED")
    tracing_status: Mapped[str] = mapped_column(String(40), default="DISABLED")
    trace_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    trace_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    validation: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    governance: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class ScanEvent(Base):
    __tablename__ = "scan_events"
    __table_args__ = (UniqueConstraint("scan_id", "revision"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=identifier)
    scan_id: Mapped[str] = mapped_column(ForeignKey("scans.id"), index=True)
    revision: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(40))
    stage: Mapped[str] = mapped_column(String(60))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(String(40), default=utcnow)


class Finding(Base):
    __tablename__ = "findings"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    scan_id: Mapped[str] = mapped_column(ForeignKey("scans.id"), index=True)
    rule_id: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)


class Artifact(Base):
    __tablename__ = "artifacts"
    __table_args__ = (UniqueConstraint("scan_id", "filename"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=identifier)
    scan_id: Mapped[str] = mapped_column(ForeignKey("scans.id"), index=True)
    artifact_type: Mapped[str] = mapped_column(String(60))
    filename: Mapped[str] = mapped_column(String(150))
    relative_path: Mapped[str] = mapped_column(String(300))
    content_type: Mapped[str] = mapped_column(String(100))
    sha256: Mapped[str] = mapped_column(String(64))
    generator: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[str] = mapped_column(String(40), default=utcnow)

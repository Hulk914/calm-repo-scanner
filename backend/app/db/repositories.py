"""Transactional scan mutations; revision and event are committed together."""

import json
import logging

from redis import Redis
from sqlalchemy import select, update

from app.core.config import get_settings
from app.db.models import Scan, ScanEvent, identifier, utcnow
from app.db.session import session

TERMINAL = {"COMPLETED", "COMPLETED_WITH_WARNINGS", "FAILED", "CANCELLED"}
logger = logging.getLogger(__name__)


def serialize(record) -> dict:
    return {column.name: getattr(record, column.name) for column in record.__table__.columns}


def get_scan(scan_id: str) -> dict | None:
    with session() as db:
        scan = db.get(Scan, scan_id)
        return serialize(scan) if scan else None


def list_scans(limit: int = 50, offset: int = 0, status: str | None = None) -> list[dict]:
    with session() as db:
        query = select(Scan).order_by(Scan.created_at.desc()).limit(limit).offset(offset)
        if status:
            query = query.where(Scan.status == status)
        return [serialize(scan) for scan in db.scalars(query)]


def create_scan(repository: str, repository_url: str, requested_ref: str | None,
                profile: str, enable_ai: bool, source_kind: str = "GITHUB") -> dict:
    with session() as db, db.begin():
        scan = Scan(id=identifier(), repository=repository, repository_url=repository_url,
                    requested_ref=requested_ref, architecture_profile=profile, enable_ai=enable_ai,
                    ai_status=get_settings().ai_status, tracing_status=get_settings().tracing_status)
        scan.source_kind = source_kind
        db.add(scan)
        db.flush()
        db.add(ScanEvent(scan_id=scan.id, revision=scan.revision, status=scan.status,
                         stage=scan.stage, message=scan.message))
        result = serialize(scan)
    publish(result)
    return result


def transition(scan_id: str, *, status: str | None = None, stage: str | None = None,
               message: str | None = None, **fields) -> dict:
    """Use an optimistic revision check so a late callback cannot overwrite a newer state."""
    for attempt in range(5):
        with session() as db, db.begin():
            record = db.get(Scan, scan_id)
            if record is None:
                raise LookupError("Unknown scan")
            if record.status in TERMINAL:
                return serialize(record)
            previous = record.revision
            values = {**fields, "revision": previous + 1, "updated_at": utcnow()}
            if status:
                values["status"] = status
                if status in TERMINAL:
                    values["completed_at"] = utcnow()
            if stage:
                values["stage"] = stage
            if message:
                values["message"] = message
            changed = db.execute(update(Scan).where(Scan.id == scan_id, Scan.revision == previous).values(**values))
            if changed.rowcount != 1:
                continue
            db.refresh(record)
            db.add(ScanEvent(scan_id=scan_id, revision=record.revision, status=record.status,
                             stage=record.stage, message=record.message))
            result = serialize(record)
        publish(result)
        return result
    raise RuntimeError("Concurrent scan state update could not be committed")


def claim_scan(scan_id: str) -> bool:
    with session() as db, db.begin():
        changed = db.execute(update(Scan).where(Scan.id == scan_id, Scan.status == "QUEUED")
                             .values(status="RUNNING", started_at=utcnow(), updated_at=utcnow(),
                                     revision=Scan.revision + 1, message="Worker claimed this scan"))
        if changed.rowcount != 1:
            return False
        record = db.get(Scan, scan_id)
        db.add(ScanEvent(scan_id=scan_id, revision=record.revision, status=record.status,
                         stage=record.stage, message=record.message))
        result = serialize(record)
    publish(result)
    return True


def publish(scan: dict) -> None:
    """Delivery is best-effort; REST can always recover the already committed revision."""
    try:
        settings = get_settings()
        with Redis.from_url(settings.redis_url.get_secret_value(), socket_connect_timeout=1, socket_timeout=1) as client:
            client.publish("archlens:scan-events", json.dumps(scan))
    except Exception:
        logger.warning("Scan progress saved; realtime notification unavailable")


def events(scan_id: str, after_revision: int = 0) -> list[dict]:
    with session() as db:
        return [serialize(item) for item in db.scalars(select(ScanEvent).where(
            ScanEvent.scan_id == scan_id, ScanEvent.revision > after_revision)
            .order_by(ScanEvent.revision).limit(500))]

"""Short HTTP operations; actual scans are always independent queued jobs."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.api.schemas.scans import ScanRequest, SampleScanRequest, ScanAccepted
from app.core.config import get_settings
from app.db.models import Finding
from app.db.repositories import get_scan, list_scans, events
from app.db.session import session
from app.scanner.repo_fetcher import SAMPLES
from app.services.artifact_service import list_artifacts, artifact_path
from app.services.scan_service import submit_scan, QueueUnavailable

router = APIRouter(tags=["scans"])


def require_scan(scan_id: UUID) -> dict:
    result = get_scan(str(scan_id))
    if result is None:
        raise HTTPException(404, detail={"code": "SCAN_NOT_FOUND", "message": "Scan not found"})
    return result


def accepted(scan: dict) -> dict:
    return {"scan_id": scan["id"], "repository": scan["repository"], "status": "QUEUED",
            "status_url": f"/api/v1/scans/{scan['id']}"}


def enqueue(*args, **kwargs):
    try:
        return accepted(submit_scan(*args, **kwargs))
    except QueueUnavailable as error:
        raise HTTPException(503, detail={"code": "QUEUE_UNAVAILABLE", "message": str(error)}) from None


@router.post("/scans", status_code=202, response_model=ScanAccepted)
def create(request: ScanRequest):
    return enqueue(request.repository, request.ref, request.architecture_profile, request.enable_ai)


@router.get("/samples")
def samples():
    if not get_settings().local_samples_enabled:
        return {"items": []}
    return {"items": [{"id": name, "name": name.replace("-", " ").title()} for name, path in SAMPLES.items() if path.is_dir()]}


@router.post("/scans/samples/{sample_id}", status_code=202, response_model=ScanAccepted)
def sample_scan(sample_id: str, request: SampleScanRequest):
    if not get_settings().local_samples_enabled or sample_id not in SAMPLES or not SAMPLES[sample_id].is_dir():
        raise HTTPException(404, detail={"code": "SAMPLE_NOT_FOUND", "message": "Unknown or disabled sample"})
    return enqueue(sample_id, None, request.architecture_profile, request.enable_ai, source_kind="SAMPLE")


@router.get("/scans")
def recent(limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0), status: str | None = None):
    items = list_scans(limit=limit, offset=offset, status=status)
    if offset == 0 and status is None:
        # Older active work must survive a refresh even after many recent completed scans.
        active = [*list_scans(limit=500, status="QUEUED"), *list_scans(limit=500, status="RUNNING")]
        items = list({item["id"]: item for item in [*items, *active]}.values())
    items = sorted((item for item in items if item["source_kind"] != "OPERATIONAL"), key=lambda item: item["created_at"], reverse=True)
    return {"items": items, "limit": limit, "offset": offset}


@router.get("/scans/{scan_id}")
def detail(scan_id: UUID):
    return require_scan(scan_id)


@router.get("/scans/{scan_id}/events")
def event_history(scan_id: UUID, after_revision: int = Query(0, ge=0)):
    require_scan(scan_id)
    return {"items": events(str(scan_id), after_revision)}


@router.get("/scans/{scan_id}/findings")
def findings(scan_id: UUID):
    require_scan(scan_id)
    with session() as db:
        return {"items": [record.payload for record in db.scalars(select(Finding).where(Finding.scan_id == str(scan_id)).order_by(Finding.rule_id))]}


@router.get("/scans/{scan_id}/artifacts")
def artifacts(scan_id: UUID):
    require_scan(scan_id)
    return {"items": list_artifacts(str(scan_id))}


@router.get("/scans/{scan_id}/artifacts/{artifact_name}")
def download_artifact(scan_id: UUID, artifact_name: str, download: bool = False):
    require_scan(scan_id)
    try:
        path, record = artifact_path(str(scan_id), artifact_name)
    except (ValueError, LookupError):
        raise HTTPException(404, detail={"code": "ARTIFACT_NOT_FOUND", "message": "Artifact not found"}) from None
    return FileResponse(path, media_type=record["content_type"], filename=record["filename"],
                        content_disposition_type="attachment" if download else "inline",
                        headers={"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox"})

"""Recover interrupted scans from durable state and RQ registries, without duplicate jobs."""

from datetime import datetime, timezone

from rq.job import Job
from rq.exceptions import NoSuchJobError

from app.core.config import get_settings
from app.db.repositories import list_scans, transition
from app.workers.queue import connection


def reconcile_stale_scans() -> None:
    settings = get_settings()
    client = connection()
    try:
        client.ping()
    except Exception:
        return  # Queue unavailability is not proof that an executing job has failed.
    for state in ("QUEUED", "RUNNING"):
        for scan in list_scans(limit=500, status=state):
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(scan["updated_at"])).total_seconds()
            if age < settings.stale_scan_grace_seconds:
                continue
            try:
                job = Job.fetch(scan["id"], connection=client)
                job_status = str(job.get_status(refresh=True)).split(".")[-1].lower()
            except NoSuchJobError:
                job_status = "missing"
            if job_status in {"failed", "stopped", "canceled", "cancelled", "missing", "finished"}:
                transition(scan["id"], status="FAILED", message="Background job stopped before persisting a final result",
                           error="INTERRUPTED_JOB")
            elif state == "RUNNING" and age > settings.rq_job_timeout_seconds + settings.stale_scan_grace_seconds:
                transition(scan["id"], status="FAILED", message="Scan exceeded its bounded execution time",
                           error="WORKER_TIMEOUT")
    client.close()

"""RQ work entry point with shared concurrency leases and terminal-state persistence."""

import logging
import time
from uuid import uuid4

from app.core.config import get_settings
from app.db.repositories import claim_scan, get_scan, transition, TERMINAL
from app.db.session import initialize_database
from app.observability.tracing import trace_scope
from app.workers.queue import connection

logger = logging.getLogger(__name__)
LEASE = """
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', ARGV[1])
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[2]) then return 0 end
redis.call('ZADD', KEYS[1], ARGV[3], ARGV[4]); redis.call('EXPIRE', KEYS[1], ARGV[5]); return 1
"""


def execute_scan(scan_id: str):
    from app.workflows.graph import build_workflow
    initialize_database()
    settings = get_settings()
    scan = get_scan(scan_id)
    if not scan or scan["status"] != "QUEUED":
        return
    deadline = time.monotonic() + settings.max_scan_duration_seconds
    token, acquired, client = str(uuid4()), False, connection()
    try:
        while time.monotonic() < deadline:
            acquired = bool(client.eval(LEASE, 1, "archlens:scan-leases", time.time(), settings.max_concurrent_scans,
                                       time.time() + settings.rq_job_timeout_seconds, token, settings.rq_job_timeout_seconds + 60))
            if acquired:
                break
            time.sleep(0.3)
        if not acquired:
            raise TimeoutError("No processing slot became available within the job deadline")
        if not claim_scan(scan_id):
            return
        with trace_scope("archlens.scan", scan_id, repository=scan["repository"], profile=scan["architecture_profile"]) as trace:
            result = build_workflow().invoke({"scan_id": scan_id, "scan": scan, "deadline": deadline, "warnings": []},
                       config={"run_name": "archlens.workflow", "configurable": {"thread_id": scan_id}, "recursion_limit": 50})
        current = get_scan(scan_id)
        transition(scan_id, status="COMPLETED_WITH_WARNINGS" if current["warnings"] else "COMPLETED",
                   stage="FINISHED", message="Architecture analysis completed", tracing_status=trace["status"],
                   trace_id=trace["trace_id"], trace_url=trace["trace_url"])
    except BaseException as error:
        logger.error("Scan %s failed (%s)", scan_id, type(error).__name__)
        transition(scan_id, status="FAILED", error=type(error).__name__,
                   message="Scan processing failed. Check repository accessibility, configured limits, and local services.")
        raise
    finally:
        if acquired:
            try:
                client.zrem("archlens:scan-leases", token)
            except Exception:
                pass
        client.close()


def job_failed(job, redis_connection, exception_type, exception_value, traceback):
    initialize_database()
    if get_scan(job.id):
        transition(job.id, status="FAILED", error="BACKGROUND_JOB_FAILED", message="The background job was interrupted or failed")

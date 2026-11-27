"""Queue admission preserves both definite failures and uncertain acknowledgements."""

from rq.exceptions import NoSuchJobError
from rq.job import Job
from rq import Callback

from app.core.security import normalize_repository, validate_ref
from app.db.repositories import create_scan, transition
from app.workers.queue import connection, get_queue


class QueueUnavailable(RuntimeError):
    """The scan submission could not be acknowledged safely."""


def submit_scan(repository: str, ref: str | None, profile: str, enable_ai: bool,
                source_kind: str = "GITHUB") -> dict:
    if source_kind == "GITHUB":
        identity, url = normalize_repository(repository)
    else:
        identity, url = repository, f"sample:{repository}"
    scan = create_scan(identity, url, validate_ref(ref), profile, enable_ai, source_kind)
    try:
        get_queue().enqueue_call("app.workers.tasks.execute_scan", args=(scan["id"],),
                                 job_id=scan["id"], result_ttl=86400, failure_ttl=86400,
                                 on_failure=Callback("app.workers.tasks.job_failed"))
    except Exception:
        try:
            job = Job.fetch(scan["id"], connection=connection())
            if job:
                return scan  # The queue accepted the ID, but the first acknowledgement was lost.
        except NoSuchJobError:
            transition(scan["id"], status="FAILED", error="QUEUE_UNAVAILABLE",
                       message="The queue could not accept this scan")
        except Exception:
            transition(scan["id"], message="Queue acknowledgement uncertain; reconciliation pending")
        raise QueueUnavailable("The queue could not acknowledge this scan; check recent scans before retrying") from None
    return scan

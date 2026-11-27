"""Queue clients are created in the process that uses them."""

from redis import Redis
from rq import Queue

from app.core.config import get_settings


def connection() -> Redis:
    return Redis.from_url(get_settings().redis_url.get_secret_value(),
                          socket_connect_timeout=2, socket_timeout=3)


def get_queue() -> Queue:
    settings = get_settings()
    return Queue(settings.rq_queue_name, connection=connection(),
                 default_timeout=settings.rq_job_timeout_seconds)

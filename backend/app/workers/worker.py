"""Run a Linux RQ worker independently of the HTTP server."""

import os

from redis import Redis
from rq import Queue, Worker

from app.core.config import get_settings
from app.core.logging import configure_logging


def main() -> None:
    if os.name == "nt":
        raise SystemExit("Run RQ workers in Linux containers or WSL2; use scripts/dev.ps1 worker.")
    settings = get_settings()
    configure_logging(settings.log_level)
    settings.prepare_storage()
    connection = Redis.from_url(settings.redis_url.get_secret_value(), socket_connect_timeout=5)
    queue = Queue(settings.rq_queue_name, connection=connection, default_timeout=settings.rq_job_timeout_seconds)
    Worker([queue], connection=connection).work(with_scheduler=False)


if __name__ == "__main__":
    main()

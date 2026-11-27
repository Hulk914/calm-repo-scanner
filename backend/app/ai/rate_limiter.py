"""Atomic project-wide application budgets and expiring AI concurrency leases."""

from contextlib import contextmanager
from datetime import datetime, timezone
import math
import time
from uuid import uuid4

from app.core.config import get_settings
from app.workers.queue import connection

# Never decrement request counts after errors: retries still consume provider quota.
RESERVE = """
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', ARGV[1])
if tonumber(redis.call('GET', KEYS[4]) or 0) >= tonumber(ARGV[6]) then return -1 end
if tonumber(ARGV[8]) > 0 and tonumber(redis.call('GET', KEYS[5]) or 0) >= tonumber(ARGV[8]) then return -2 end
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[3]) then return 0 end
if tonumber(redis.call('GET', KEYS[2]) or 0) >= tonumber(ARGV[4]) then return 0 end
if tonumber(redis.call('GET', KEYS[3]) or 0) + tonumber(ARGV[7]) > tonumber(ARGV[5]) then return 0 end
redis.call('ZADD', KEYS[1], ARGV[2], ARGV[9]); redis.call('EXPIRE', KEYS[1], 120)
redis.call('INCR', KEYS[2]); redis.call('EXPIRE', KEYS[2], 120)
redis.call('INCRBY', KEYS[3], ARGV[7]); redis.call('EXPIRE', KEYS[3], 120)
redis.call('INCR', KEYS[4]); redis.call('EXPIRE', KEYS[4], 172800)
if tonumber(ARGV[8]) > 0 then redis.call('INCR', KEYS[5]); redis.call('EXPIRE', KEYS[5], 86400) end
return 1
"""


class AIUnavailable(RuntimeError):
    """Only this safe status category, never a raw provider message, crosses service boundaries."""

    def __init__(self, status: str):
        self.status = status
        super().__init__(status)


class Permit:
    def __init__(self, client, token_key: str, estimate: int):
        self.client, self.token_key, self.estimate = client, token_key, estimate

    def reconcile(self, actual: int | None):
        if actual is not None and actual >= 0:
            self.client.incrby(self.token_key, actual - self.estimate)


@contextmanager
def reserve(kind: str, scan_id: str, estimate: int, deadline: float):
    settings = get_settings()
    rpm = getattr(settings, f"gemini_{kind}_rpm")
    tpm = getattr(settings, f"gemini_{kind}_tpm")
    rpd = getattr(settings, f"gemini_{kind}_rpd")
    if estimate > tpm:
        raise AIUnavailable("CONTEXT_BUDGET_EXCEEDED")
    client = connection()
    lease = str(uuid4())
    waiting_until = min(deadline, time.monotonic() + settings.llm_max_wait_seconds)
    acquired = False
    first = True
    try:
        while first or time.monotonic() < waiting_until:
            first = False
            now = time.time()
            prefix = f"archlens:ai:{kind}:"
            minute = str(math.floor(now / 60))
            day = datetime.now(timezone.utc).strftime("%Y%m%d")
            keys = ["archlens:ai:leases", prefix + "requests:" + minute,
                    prefix + "tokens:" + minute, prefix + "daily:" + day,
                    "archlens:ai:scan:" + scan_id]
            try:
                outcome = client.eval(RESERVE, 5, *keys, now,
                                      now + settings.llm_request_timeout_seconds + 10,
                                      settings.ai_max_concurrent_calls, rpm, tpm, rpd, estimate,
                                      settings.llm_max_calls_per_scan if kind == "chat" else 0, lease)
            except Exception:
                raise AIUnavailable("COORDINATION_UNAVAILABLE") from None
            if outcome == -1:
                raise AIUnavailable("DAILY_BUDGET_EXHAUSTED")
            if outcome == -2:
                raise AIUnavailable("SCAN_CALL_BUDGET_EXHAUSTED")
            if outcome == 1:
                acquired = True
                yield Permit(client, keys[2], estimate)
                return
            time.sleep(min(0.5, max(0, waiting_until - time.monotonic())))
        raise AIUnavailable("RATE_LIMITED")
    finally:
        if acquired:
            try:
                client.zrem("archlens:ai:leases", lease)
            except Exception:
                pass  # Lease expires if coordination disappears while a request is running.
        client.close()

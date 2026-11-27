"""Initialize exporters inside job processes; tracing failures never rerun application work."""

from contextlib import ExitStack, contextmanager, suppress
import re

import langsmith as ls
from urllib3.util import Retry

from app.core.config import get_settings
from app.scanner.secret_redactor import redact


def safe_payload(value, depth: int = 0):
    if depth > 5:
        return "[bounded]"
    if isinstance(value, dict):
        return {str(key): safe_payload(item, depth + 1) for key, item in list(value.items())[:40]
                if not re.search(r"password|secret|api.?key|authorization|operation|settings|callback", str(key), re.I)}
    if isinstance(value, (list, tuple)):
        return [safe_payload(item, depth + 1) for item in value[:20]]
    if isinstance(value, str):
        return redact(value)[0][:2000]
    if value is None or isinstance(value, (int, float, bool)):
        return value
    return type(value).__name__


@contextmanager
def trace_scope(name: str, scan_id: str, **metadata):
    settings = get_settings()
    reference = {"status": settings.tracing_status, "trace_id": None, "trace_url": None}
    stack, client, run = ExitStack(), None, None
    try:
        if settings.tracing_status == "CONFIGURED":
            try:
                def export_error(error):
                    reference["status"] = "EXPORT_WARNING"

                client = ls.Client(api_url=settings.langsmith_endpoint,
                    api_key=settings.langsmith_api_key.get_secret_value(),
                    workspace_id=settings.langsmith_workspace_id, timeout_ms=2000,
                    retry_config=Retry(total=0), prefer_profile_auth=False,
                    hide_inputs=True if settings.langsmith_hide_inputs else safe_payload,
                    hide_outputs=True if settings.langsmith_hide_outputs else safe_payload,
                    hide_metadata=safe_payload, tracing_sampling_rate=settings.langsmith_tracing_sampling_rate,
                    tracing_error_callback=export_error)
                destination = ({"address": ls.agent_address(settings.langsmith_agent_id, settings.langsmith_agent_environment)}
                               if settings.langsmith_agent_id else {"project_name": settings.langsmith_project})
                stack.enter_context(ls.tracing_context(enabled=True, client=client, **destination))
                run = stack.enter_context(ls.trace(name, run_type="chain", inputs={"scan_id": scan_id},
                    metadata=safe_payload({"scan_id": scan_id, **metadata}), tags=["archlens", "local-poc"]))
                reference.update(status="PENDING_EXPORT", trace_id=str(run.id))
            except Exception:
                with suppress(Exception):
                    stack.close()
                stack = ExitStack()
                reference["status"] = "EXPORT_WARNING"
                stack.enter_context(ls.tracing_context(enabled=False))
        else:
            # Override ambient tracing environment variables as well as local settings.
            stack.enter_context(ls.tracing_context(enabled=False))
        try:
            yield reference
        except BaseException as error:
            if run is not None:
                run.error = type(error).__name__
            raise
    finally:
        with suppress(Exception):
            stack.close()
        if client:
            with suppress(Exception):
                client.flush(timeout=2)
            # Ask the SDK/server for the correct account-region URL rather than inventing one.
            if run is not None and settings.langsmith_agent_id:
                try:
                    project = client.sessions.resolve(kind="AGENT", id=settings.langsmith_agent_id,
                                environment=settings.langsmith_agent_environment.upper(), timeout=2)
                    result = client.runs.get_url(str(run.id), project_id=str(project.session_id),
                                trace_id=str(run.trace_id or run.id), timeout=2)
                    reference["trace_url"] = result.url
                except Exception:
                    reference["status"] = "EXPORT_WARNING"

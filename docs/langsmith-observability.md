# LangSmith observability

LangSmith instrumentation is implemented for locally executed scans and architecture questions. Hosted telemetry is optional; SQLite events and artifacts remain the application's durable result record. Successful live trace ingestion has not been verified by the agent.

## Configuration

Use root `.env` with Compose. Both API and workers need the tracing settings; Angular receives availability information and optional trace links, never credentials.

| Setting | Behavior |
| --- | --- |
| `LANGSMITH_TRACING=true` | Enable tracing when credentials/destination are complete. |
| `LANGSMITH_API_KEY` | Tracing key; `LANGCHAIN_API_KEY` is accepted as an alias. |
| `LANGSMITH_PROJECT` | Project destination; `LANGCHAIN_PROJECT` is accepted as an alias. |
| `LANGSMITH_AGENT_ID`, `LANGSMITH_AGENT_ENVIRONMENT` | Alternative existing agent/environment destination, set together without project variables. |
| `LANGSMITH_ENDPOINT`, `LANGSMITH_WORKSPACE_ID` | Match the account region and workspace requirements. |
| `LANGSMITH_TRACING_SAMPLING_RATE` | Default 1.0; lower it for routine development if useful. |
| `LANGSMITH_HIDE_INPUTS`, `LANGSMITH_HIDE_OUTPUTS` | Default true; richer safe payload views are optional. |

Canonical nonempty variable names take precedence over aliases. The user's supplied project naming convention is supported; an external agent is not required when using project routing. Do not combine project and agent destination settings. Recreate containers after editing `.env`. See [environment settings](environment.md) and [manual operation](local-run.md).

## What is instrumented

`backend/app/observability/tracing.py` initializes scopes inside the process performing the operation. `archlens.scan` starts inside the RQ job, with scan ID, public repository identity, and profile metadata. `archlens.ask` has scan/question correlation. LangGraph/LangChain supply workflow/model spans; explicit instrumentation also covers graph lookup, context indexing, and semantic retrieval.

Trace context does not automatically cross the enqueue/process boundary. The scan ID correlates HTTP admission with job processing. Enrichment validation executes inside the enrichment node; accepted/rejected results are saved in its artifact, not represented as an independent factuality guarantee.

Inputs/outputs are hidden by default. Optional visible payloads use bounded serialization and redaction, dropping credential-like fields and truncating deep/large content. Metadata and errors need their own safeguards; hiding inputs alone is insufficient. Repository instructions remain untrusted and do not acquire execution privileges.

Flushing is best-effort and bounded. Export failures produce safe observability status/warnings rather than rerunning or failing the architecture workflow. Disabled/unconfigured tracing explicitly overrides ambient tracing enablement. Tracing can remain enabled when Gemini is off, or disabled while Gemini is enabled.

`CONFIGURED` means settings are present. `PENDING_EXPORT` or a locally allocated run ID does not prove ingestion. For agent routing, the implementation attempts to obtain an SDK/server-derived URL; project routing currently relies on finding the trace in the configured LangSmith project. An absent shortcut is not itself proof that export failed.

## Recruiter inspection

Open the configured project using the user's logged-in account. Search by scan ID, inspect `archlens.scan`, then inspect a separate `archlens.ask`. Show stage hierarchy, conditional/fallback execution, latency and provider-reported token usage when actually available. Hidden payloads still permit structural inspection. Do not fabricate usage or equate an observability cost estimate with billed spend.

Sampling reduces telemetry volume but is not a hard usage ceiling: one root can contain many runs. Use the existing allowance; no paid online evaluation or hosted execution is required. Do not automatically publish traces or share workspace access for the demonstration.

Relevant documentation already consulted: [LangGraph tracing](https://docs.langchain.com/langsmith/trace-with-langgraph), [payload masking](https://docs.langchain.com/langsmith/mask-inputs-outputs), and [sampling](https://docs.langchain.com/langsmith/sample-traces).

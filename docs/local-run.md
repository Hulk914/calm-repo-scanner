# Run ArchLens locally and test manually

The core application is implemented. Verification is now user-led; no automatic end-to-end reruns or live AI calls are needed for routine edits. The sample application directories are not populated yet, so start with a public GitHub repository.

## Start the complete application

Start Docker Desktop with its Linux engine, then open PowerShell in the `CALM-POC` directory. Your configured root `.env` is the configuration source for all containers. Keep that file; do not replace it with `.env.example`.

```powershell
docker compose build backend frontend
docker compose up -d --no-build --scale worker=2
docker compose ps
```

The first command includes the latest source changes. Later starts without code changes need only the second command. Existing scans and artifacts are kept in named Docker volumes.

| Page | URL |
| --- | --- |
| Application | http://localhost:4200 |
| API Swagger | http://localhost:8000/docs |
| Dependency readiness | http://localhost:8000/api/v1/health |
| API liveness | http://localhost:8000/api/v1/health/live |

The readiness response should show API, storage, queue, and Chroma as available. Gemini and LangSmith should say `CONFIGURED` when their settings are complete; this means configured, not a successful live authentication check.

## Credentials and feature switches

The root `.env` supports your existing variable names. Values are passed to the API and workers at runtime and are never embedded in the Angular build.

| Setting | Required for |
| --- | --- |
| `GOOGLE_API_KEY` or `GEMINI_API_KEY` | Gemini chat and embeddings. Canonical `GEMINI_API_KEY` takes precedence if both exist. |
| `LLM_ENABLED=true` | Enables Gemini globally; the scan form's AI enrichment toggle must also be on. |
| `GEMINI_CHAT_MODEL`, `GEMINI_EMBEDDING_MODEL` | Configurable model IDs; retain the configured values unless the provider reports them unavailable. |
| `LANGSMITH_API_KEY` or `LANGCHAIN_API_KEY` | LangSmith tracing. Canonical `LANGSMITH_API_KEY` takes precedence. |
| `LANGSMITH_TRACING=true` | Enables tracing independently of Gemini. |
| `LANGCHAIN_PROJECT` or `LANGSMITH_PROJECT` | Your project destination. Canonical `LANGSMITH_PROJECT` takes precedence. |
| `LANGSMITH_ENDPOINT` | API endpoint matching your LangSmith account region. |
| `LANGSMITH_WORKSPACE_ID` | Set if your account/key requires explicit workspace selection. |

If you use project routing, leave `LANGSMITH_AGENT_ID` and `LANGSMITH_AGENT_ENVIRONMENT` unset. Agent routing is an alternative requiring both variables and an existing external agent; do not combine the two destination modes.

For fewer development traces, optionally set `LANGSMITH_TRACING_SAMPLING_RATE=0.25`. Use `1.0` when you want the complete short recruiter demonstration. Sampling controls telemetry volume, not a guaranteed usage limit. Inputs and outputs are hidden by default; node timings and execution structure can still be inspected.

After changing `.env`, recreate the containers so the new values are loaded:

```powershell
docker compose up -d --no-build --force-recreate --scale worker=2
```

`docker compose restart` alone keeps the old container environment. Existing completed scans are not automatically enriched after keys are added; submit a new scan with AI enrichment enabled.

## Manual walkthrough

1. Open the application and confirm that the header says live updates are connected.
2. Enter a small public repository, for example `fastapi/full-stack-fastapi-template`. Start with `GENERAL`; choose `THREE_TIER` when you want its layer requirements evaluated.
3. Enable AI enrichment for a new scan to exercise your Gemini key. Leave it off for a deterministic baseline.
4. Start another scan while the first is running. Confirm that each card progresses independently.
5. Refresh the browser while work is active; the cards should return from persisted state.
6. Open a completed scan and inspect Overview, CALM Architecture, CALM JSON, Verification, Workflow, Dependencies & Evidence, AI Insights, Ask Architecture, and Artifacts.
7. Compare CALM schema validity with rule findings and coverage. A valid schema does not imply a compliant or secure application. Unknown static relationships can reduce coverage.
8. Ask `Which services use a database?` or `What technologies are used?` These should work deterministically even when AI is off.
9. With a successfully indexed AI-enabled scan, ask `What architectural improvements are recommended?` Look for `RAG_ENHANCED` and supporting evidence. If quotas or model calls fail, expect an explicit unavailable response and retained deterministic results.
10. Open your LangSmith dashboard in the configured project. Find `archlens.scan` and `archlens.ask` roots using the scan ID in metadata. Inspect nested stages/model calls and token usage where the provider supplies it. Project routing may not return a trace shortcut in ArchLens; the LangSmith project remains the inspection path.
11. Download JSON and image artifacts. Architecture diagrams use official CALM Docify source with local Mermaid rendering; workflow diagrams come from the compiled LangGraph graph.

To inspect the polling fallback, block the WebSocket request in browser developer tools and refresh, then run a scan. The application should keep active cards updated through REST polling. Unblock it and use Reconnect or refresh to recover live updates.

## Logs and stopping

```powershell
docker compose logs -f --tail 100 backend worker
docker compose down
```

`down` preserves the named volumes. Avoid `down -v` unless you intentionally want to erase local scan state, queue data, and vectors.

## If something fails

- **Startup/build:** share the failed command and its error text, with credentials removed.
- **Scan:** share the scan ID, selected profile, AI toggle state, failing stage, and relevant backend/worker log lines.
- **Gemini:** inspect AI status and warnings first. Missing credentials, invalid models, HTTP 429, and embedding failures should degrade to deterministic results.
- **LangSmith:** check tracing enabled, key, project destination, endpoint region, and workspace. Tracing configuration does not establish successful export.
- **After editing code:** rebuild the changed image. Backend/worker changes need `docker compose build backend`; Angular changes need `docker compose build frontend`. Then run the startup command again.

No automated test suite has been introduced. The user reports that the application runs and Google is rate limiting. Successful live Gemini enrichment, real-embedding semantic answers, and LangSmith export have not been verified by the agent. The two sample applications remain deferred; the design and interview documentation is now delivered.

## Targeted troubleshooting

| Symptom | First check |
| --- | --- |
| Google 429/rate-limited AI | Inspect the safe AI status and warnings. Local budgets cannot raise provider quota. Avoid repeated resubmissions; leave AI off for deterministic work while quota is unavailable. |
| Invalid model/key | Check configured names and provider access; no paid model/provider is substituted. Do not share key values in an issue report. |
| Embedding/Chroma failure | Check `/health`, the Chroma container, and indexing status. A factual graph question does not require semantic indexing. |
| Queue unavailable | Check Valkey and worker logs. A failed admission should not be mistaken for a successful 202. |
| SQLite locking | Confirm one shared local database volume, short-lived processes, and matching API/worker settings. Avoid separate host/container databases or a live synchronized database file. |
| Git retrieval failure | Check public repository/ref, resource limits, and worker network access. The scanner will not install dependencies or execute repository code to resolve it. |
| CALM invalid | Read `calm-validation.json`; do not confuse a schema failure with a policy failure. Original/repair diagnostics are retained where applicable. |
| Missing image | Check worker Node/browser/tool paths and warnings. JSON and available Mermaid source remain downloadable. |
| Socket disconnect | Check the frontend origin and `/api` proxy upgrades; active scans should use polling. Refresh/reconnect reconciles persisted state. |
| Interrupted job | Inspect persisted stage and RQ state; stale reconciliation marks failed work. There is no automatic checkpoint resume; submit a new scan after resolving the cause. |

These are diagnostic starting points, not a request to run the complete walkthrough after every edit. Share only the relevant scan ID, stage, and sanitized log excerpt when something breaks.

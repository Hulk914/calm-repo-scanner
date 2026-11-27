# ArchLens backend

Use Python 3.12. From the repository root, `./scripts/dev.ps1 setup` creates the isolated runtime, installs locked dependencies, and copies example environment files only when real files do not already exist.

Run `./scripts/dev.ps1 backend` for direct API development. Configuration comes from `backend/.env`; exported environment variables take precedence. Relative storage paths resolve against the repository root regardless of working directory.

The live endpoint is `http://localhost:8000/api/v1/health/live`; dependency readiness is `/api/v1/health` and Swagger is `/docs`. Readiness reports missing queue infrastructure as degraded. Missing Gemini/LangSmith credentials do not prevent API startup.

Run workers under Docker or WSL2. `./scripts/dev.ps1 worker` starts the configured Linux worker replicas using the root Compose configuration. Do not mix direct Windows API persistence with container workers; use the all-Compose route for scans until shared state is verified.

The complete shared-volume Compose stack has been exercised. HTTP handlers validate/admit jobs and query durable state; RQ jobs call the compiled LangGraph. Scanner, graph, CALM, governance, RAG, and observability concerns remain separate. Provider failures use safe status categories rather than returning raw exception bodies.

For an optional Linux/WSL2 development setup, run the API and worker from `backend` using the same `backend/.env`, absolute shared data paths, and reachable Valkey/Chroma addresses:

```bash
uv sync --frozen
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
# Another terminal in backend:
uv run python -m app.workers.worker
```

Native Windows workers are intentionally rejected. Direct-process development was not verified as a full alternative to Compose. See [API contracts](../docs/api-contracts.md), [environment settings](../docs/environment.md), and [workflow](../docs/langgraph-workflow.md).

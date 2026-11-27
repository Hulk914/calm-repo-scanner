# Environment reference

Root `.env` is authoritative for Compose. `backend/.env` is for direct-process development. Process variables override dotenv values; Compose supplies the root settings to API/workers. Keep real files ignored and never copy keys into Angular, Docker build arguments, screenshots, or shared logs. Example files contain no credentials.

| Variables | Required/default behavior |
| --- | --- |
| `GOOGLE_API_KEY` or `GEMINI_API_KEY` | Optional for deterministic scans; required for Gemini. Nonempty canonical `GEMINI_API_KEY` takes precedence. |
| `LLM_ENABLED` | Example default false; true enables the integration globally. New scans also need their AI toggle enabled. |
| `LLM_ENRICHMENT_ENABLED`, `LLM_ARCHITECTURE_REVIEW_ENABLED` | Enable individual optional stages. |
| `GEMINI_CHAT_MODEL`, `GEMINI_EMBEDDING_MODEL` | Model IDs, configurable without provider fallback. Example candidates: `gemini-3.5-flash-lite`, `gemini-embedding-001`; access/quotas are account-dependent. |
| `LANGSMITH_API_KEY` or `LANGCHAIN_API_KEY` | Optional tracing credential; canonical name takes precedence. |
| `LANGSMITH_TRACING` | Example default false; tracing is independent of Gemini. |
| `LANGSMITH_PROJECT` or `LANGCHAIN_PROJECT` | Project destination; canonical name takes precedence. |
| `LANGSMITH_AGENT_ID`, `LANGSMITH_AGENT_ENVIRONMENT` | Alternative destination mode; both required together, without project variables. |
| `LANGSMITH_ENDPOINT`, `LANGSMITH_WORKSPACE_ID` | Account region endpoint and optional/required-by-key workspace selection. |
| `LANGSMITH_TRACING_SAMPLING_RATE` | Default 1.0; optionally 0.25 for less development telemetry. Not a billing cap. |
| `LANGSMITH_HIDE_INPUTS`, `LANGSMITH_HIDE_OUTPUTS` | Default true; metadata and error redaction remain separate safeguards. |
| `DATABASE_URL` | Persistent SQLite. Compose uses `sqlite:////data/db/archlens.db`. |
| `REDIS_URL` | Compose uses `redis://valkey:6379/0`; direct development uses IPv4 loopback. |
| `CHROMA_HOST`, `CHROMA_PORT` | `chromadb:8000` internally, `127.0.0.1:8001` from the host. |
| `REPOSITORY_STORAGE_DIR`, `ARTIFACT_STORAGE_DIR` | Shared `/data/repos` and `/data/artifacts` in Compose. |
| `FRONTEND_PORT`, `API_PORT`, `FRONTEND_ORIGIN` | Host defaults 4200, 8000, and `http://localhost:4200`. |
| `WORKER_REPLICAS`, `MAX_CONCURRENT_SCANS` | Defaults 2. Match worker scaling and the shared processing cap. |
| `MAX_SCAN_DURATION_SECONDS`, `RQ_JOB_TIMEOUT_SECONDS` | Defaults 600 and 660; worker timeout must exceed scan deadline. |
| `MAX_REPO_SIZE_MB`, `MAX_FILE_SIZE_KB`, `MAX_FILES_PER_REPO` | Defaults 50 MB, 256 KB, and 5,000 supported files. |
| `GEMINI_CHAT_*`, `GEMINI_EMBEDDING_*`, `AI_MAX_CONCURRENT_CALLS` | Shared local RPM/TPM/RPD and concurrency budgets, not provider quota guarantees. |
| `LLM_MAX_RETRIES`, timeout/wait/delay variables | Bounded gateway retry policy; see the commented example. |
| `MAX_CHUNKS_PER_SCAN`, `RAG_*`, `MAX_AI_CONTEXT_CHARS` | Bounded indexing/retrieval/context; context default 20,000 characters. |
| `QUESTION_MAX_CHARS`, `QA_DEADLINE_SECONDS` | Defaults 2,000 characters and 45-second response deadline. |
| `CALM_SCHEMA_VERSION`, `CALM_*`, `MERMAID_CLI_BIN` | Bundled schema 1.3 and installed tool/resource paths. |
| `CHROMIUM_EXECUTABLE_PATH`, `DIAGRAM_TIMEOUT_SECONDS` | Local renderer browser and default 60-second command bound. |
| `LOCAL_SAMPLES_ENABLED` | Enables allowlisted sample routes; no sample inputs are currently shipped. |

See [root](../.env.example) and [backend](../backend/.env.example) examples for every variable and comment. Chroma/Valkey need no external API credentials. Gemini and optional LangSmith are the only external integrations requiring keys; no OpenAI key or cloud hosting account is required.

After `.env` changes, use `docker compose up -d --no-build --force-recreate --scale worker=2`; restart alone retains old environment values. Source changes require rebuilding the relevant image first. New credentials do not retroactively enrich completed scans.

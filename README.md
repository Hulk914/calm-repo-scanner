# ArchLens

Architecture discovery and governance for public repositories, with evidence-backed graphs, FINOS CALM, Gemini, LangGraph, and LangSmith.

**Status: core local PoC and documentation delivered.** The user reports that the application runs; Google is currently returning rate-limit errors. Deterministic scans, CALM, governance, artifacts, and graph-based Q&A work independently of AI. Successful live Gemini enrichment/RAG and LangSmith export are not claimed verified. The two demonstration applications are intentionally deferred.

Start with the [local run and manual testing guide](docs/local-run.md). The original [implementation plan](docs/implementation-plan.md) and [progress record](docs/implementation-progress.md) describe the scope and remaining work.

- [Implementation progress](docs/implementation-progress.md)
- [LangSmith integration and recruiter demonstration](docs/langsmith-observability.md)
- [Docker Compose environment template](.env.example)
- [Direct backend environment template](backend/.env.example)
- [System design and trade-offs](docs/system-design.md)
- [LangGraph workflow](docs/langgraph-workflow.md)
- [AI and RAG](docs/ai-and-rag.md)
- [CALM integration](docs/calm-integration.md)
- [Governance and scoring](docs/governance-rules.md)
- [API contracts](docs/api-contracts.md)
- [Environment reference](docs/environment.md)
- [Interview demonstration](docs/interview-demo.md)

LangSmith instrumentation covers workflow execution, retrieval, Gemini calls, and architecture Q&A. Its credentials and availability remain independent of deterministic scanning.

## Configuration preparation

For Docker Compose mode, create a root `.env` only if it does not already exist:

```powershell
if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
```

For direct backend execution, configuration instead comes from `backend/.env`. The recommended complete stack uses Docker Compose, which shares its database and artifacts correctly between the API and workers.

```powershell
docker compose build backend frontend
docker compose up -d --no-build --scale worker=2
```

Open [ArchLens](http://localhost:4200), [Swagger](http://localhost:8000/docs), or [service readiness](http://localhost:8000/api/v1/health). Docker Desktop must be running with Linux containers.

Use root `.env` for Compose. `GOOGLE_API_KEY` and `GEMINI_API_KEY` are accepted; `LANGCHAIN_PROJECT` and `LANGSMITH_PROJECT` are accepted. Canonical names take precedence when both are set. Gemini additionally requires `LLM_ENABLED=true` and the per-scan AI enrichment toggle. Never put keys in Angular configuration or overwrite your configured `.env` with the example.

## Local execution target

The application uses an Angular frontend, FastAPI API, two Linux RQ workers, Valkey, and one persistent ChromaDB server. SQLite, repository snapshots, and artifacts use shared local Docker volumes. Gemini and LangSmith are optional outbound integrations using the user's available free usage.

The backend uses an isolated Python 3.12 environment. Workers run in Linux containers or WSL2. Convenience commands are in `scripts/dev.ps1`; the manual guide provides explicit Compose commands for starting, stopping, rebuilding, and reading logs.

## Project constraints

Deterministic evidence remains authoritative. AI can add grounded inferences and advisory explanations. CALM schema validation, architectural policy compliance, and verification coverage will be reported separately. Automated tests and test infrastructure are excluded at this stage, as requested in the brief; builds, startup checks, and documented manual verification are included.

## What ArchLens does

ArchLens turns a public repository into an inspectable architecture model. It reads dependency manifests, source declarations, and deployment configuration; associates components and relationships with sanitized file/line evidence; produces a FINOS CALM document; and evaluates a small explicit policy set. This makes architectural assumptions easier to inspect than an unsupported AI-generated diagram.

Architecture as Code provides a versionable, machine-readable representation that can be validated and later used for architecture drift analysis or CI gates. The internal graph remains richer than CALM: package dependencies and source relationships are retained without pretending every library is a deployable service.

Gemini can enrich uncertain relationships, provide advisory reviews, and synthesize answers from retrieved evidence. Its output cannot override deterministic facts or policy scores. LangSmith provides optional developer-facing traces; it is not the application database.

## Technology choices

| Technology | Why it is used |
| --- | --- |
| Angular, Material, Signals, RxJS | Typed dashboard, reusable controls, small application state, asynchronous recovery without NgRx. |
| FastAPI, Pydantic | Validated transport contracts, OpenAPI, and WebSocket gateway. |
| SQLite, SQLAlchemy | Durable single-user state shared by API/workers, with short WAL transactions. |
| Valkey, RQ | Independent background processes, queueing, Pub/Sub, and shared AI coordination. |
| NetworkX | Dependency categories, traversal, and cycle analysis without operating a graph database. |
| LangGraph, LangChain | Explicit conditional orchestration and provider/vector integrations. |
| Gemini, ChromaDB | Optional structured synthesis and scan-isolated semantic retrieval. |
| CALM, Mermaid CLI | Standard architecture representation and local diagrams derived from machine-readable definitions. |
| LangSmith | Optional inspection of workflow and question traces using the user's available usage. |

Pinned application versions include Angular/Material 22.3.0, TypeScript 6.0.3, Python 3.12.16, FastAPI 0.165.0, SQLAlchemy 2.1.9, RQ 3.0.0, Valkey 8.1.3, ChromaDB 1.5.9, LangChain 1.5.2, LangGraph 1.2.24, LangSmith 0.16.2, CALM CLI 1.74.2 with schema 1.3, and Mermaid CLI 12.2.0. Exact direct and transitive dependencies live in the Python and Node lockfiles.

## Repository structure

```text
frontend/src/app/
  core/                    API, socket, and Signals store services
  features/                Dashboard, scan cards, and nine-tab scan details
  shared/models/           Typed transport and result models
backend/app/
  api/                     HTTP/WebSocket routers and request schemas
  core/                    Settings, logging, input/path safeguards
  db/                      SQLAlchemy models, sessions, revisioned persistence
  scanner/                 Git retrieval, inventory, redaction, parsers, discovery
  dependency_graph/        Typed graph, traversal, cycle examples
  ai/                      Structured outputs, retry owner, shared quota control
  rag/                     Evidence chunks, embeddings, Chroma, retrieval
  workflows/               Actual compiled LangGraph and diagram generation
  calm/                    Mapper, official validator, Docify diagram source
  governance/              Evidence-aware rules and weighted score/coverage
  observability/           Optional sanitized LangSmith scopes
  services/                Scan admission, artifact registry, architecture Q&A
  workers/                 RQ entry points, concurrency leases, recovery
architecture/              Official schemas/license, pattern, policies, template
tools/                     Locked CALM and Mermaid packages
scripts/                   PowerShell convenience commands
samples/                   Documentation only; demo applications deferred
docs/                      Design, operation, contracts, decisions, demonstration
```

Compose uses named volumes for live state; direct development uses ignored `data/` directories. API and worker containers must see the same database and artifacts. Do not combine separate Windows and container databases and expect them to represent the same scans.

## Discovery coverage and limitations

Supported readers cover npm manifests/lockfiles, Angular/Nx project configuration, Python manifests/AST, Maven/Gradle declarations, Spring configuration, Dockerfiles, Compose, OpenAPI indicators, and GitHub Actions indicators. Framework detection includes Angular, React, Vue, Express/NestJS, FastAPI, Flask, Django, and Spring Boot. Static support is deliberately bounded rather than compiler-grade.

`CONFIRMED` means a recognized static declaration supports a fact; it does not mean runtime traffic was observed. Documentation links do not establish runtime calls. A database driver does not establish a database connection. Dynamic endpoints, unsupported syntax, and ambiguous monorepo boundaries can leave useful partial results and unknown findings. Credential examples in repository source/documentation can also produce pattern findings; this is not a comprehensive security audit.

Only public GitHub inputs are supported. Scanned code, installs, builds, scripts, and submodules are never executed. The PoC has local persistence and no production authentication. Queue execution is not exactly once; recovery marks interrupted work failed rather than resuming a durable LangGraph checkpoint.

## Rate limits and troubleshooting

Google rate limiting is a current user-reported limitation. Requests use shared application budgets and bounded transient retries, then preserve deterministic results when AI cannot proceed. Application settings cannot raise Google's account quota, and there is no paid-provider fallback. See [AI and RAG](docs/ai-and-rag.md) for the difference between local budget exhaustion and provider errors.

Start diagnosis with `docker compose ps`, `/api/v1/health`, scan warnings, and `docker compose logs --tail 100 backend worker`. Missing keys do not block startup. Recreate containers after environment changes; rebuild the relevant image after source changes. [The local guide](docs/local-run.md) covers commands, manual checks, and what to report for a failure.

## Future extensions

Deferred work includes the compliant/violating samples, automated tests, deeper AST analysis, private-repository authentication, incremental scans, commit-to-commit drift, GitHub webhooks, CI architecture gates, cross-repository storage such as Neo4j, enterprise access control, and distributed persistence. None is required to operate the current local PoC.

# ArchLens local PoC implementation plan

Prepared on 27 November 2026 for the supplied ArchLens brief and the requested LangSmith addition.

Historical implementation plan: the current agreed deliverable is the working core PoC plus documentation. Demo applications and additional feature work were deferred at the user's request. Consult [implementation progress](implementation-progress.md) for actual status rather than treating every planned item below as delivered.

Build an interview-ready local application that discovers repository architecture from static evidence, represents it with FINOS CALM, evaluates governance rules, and uses Gemini for grounded enrichment and Q&A. Include LangSmith tracing as a deliverable using the user's available free usage.

This delivery covers planning and environment templates. The brief's 25 implementation tasks define the subsequent build; none of those application features are represented as already implemented.

## Scope and completion target

Keep every core capability in the brief: public GitHub scans, concurrent background jobs, durable status, evidence and dependency graphs, ChromaDB RAG, Gemini structured outputs, LangGraph routing, CALM validation and images, governance, Angular results, Q&A, two sample applications, local deployment, and detailed documentation.

Apply the requested change to the brief's LangSmith exclusion: implement hosted LangSmith observability, configurable through server-side environment variables. Gemini and LangSmith are independent optional runtime integrations. Missing keys, exhausted free usage, or exporter errors must not prevent deterministic results. Use no paid model fallback or hosted application deployment.

The PoC is a single-user application with local persistence. Exclude production authentication, Kubernetes, cross-repository graph storage, Neo4j, private repository credentials, CI/CD integration, and automated tests. Do not introduce test directories, fixtures, test frameworks, or generated Angular spec files. Manual builds, API calls, browser checks, and demonstration inputs are allowed.

Use the existing `CALM-POC` directory as the monorepo root; `ArchLens` is the product name. This avoids another unnecessary enclosing directory.

## Local architecture

```mermaid
flowchart LR
    Browser[Browser] --> Frontend[Angular frontend and same-origin proxy]
    Frontend -->|REST and WebSocket| API[FastAPI]
    API --> DB[(SQLite)]
    API -->|enqueue scan ID| Queue[(Valkey and RQ)]
    Queue --> Workers[Two Linux RQ workers]
    Workers --> Workflow[Compiled LangGraph workflow]
    Workflow --> Repo[Isolated repository snapshot]
    Workflow --> Graph[Evidence-backed NetworkX graph]
    Workflow --> CALM[Official CALM CLI and local Chromium]
    Workflow --> DB
    Workflow --> Artifacts[(Shared artifact volume)]
    Workflow --> Chroma[(Single ChromaDB server)]
    API --> Chroma
    Workflow -. bounded optional calls .-> Gemini[Gemini Developer API]
    API -. Q&A .-> Gemini
    Workflow -. optional sanitized traces .-> Smith[LangSmith]
    API -. Q&A traces .-> Smith
    Workers -->|persist then publish| Queue
    Queue -->|Pub/Sub| API
```

This diagram is the proposed system architecture. During implementation, the downloadable workflow diagram must be generated from the actual compiled LangGraph graph.

| Component | Responsibility and planned choice |
| --- | --- |
| Frontend | Angular standalone components, strict TypeScript, Signals store, Material, SCSS, RxJS, HttpClient, and one native WebSocket connection. |
| API | FastAPI with Pydantic contracts; accepts work, queries persistent results, serves registered artifacts, and handles bounded Q&A. |
| Workers | Two Linux RQ worker processes execute scans outside HTTP handlers. No CPU-heavy or blocking work on the API event loop. |
| Persistence | SQLAlchemy and SQLite with WAL, foreign keys, short transactions, and a five-second busy timeout. |
| Queue and coordination | Valkey for RQ, progress Pub/Sub, shared AI quota budgets, and expiring concurrency leases. |
| Dependency graph | Pydantic node, edge, and evidence models plus NetworkX MultiDiGraph. Persist JSON; reconstruct for graph queries. |
| RAG | One HTTP ChromaDB service, `langchain-chroma`, and Gemini embeddings. No competing embedded writers. |
| AI | Central `langchain-google-genai` clients, validated structured output, bounded context, shared rate limits, and one retry policy. |
| Orchestration | LangGraph StateGraph with explicit conditional edges, deterministic fallback, and one CALM correction attempt. |
| CALM and rendering | Official versioned schema bundle, pinned `@finos/calm-cli`, `@mermaid-js/mermaid-cli`, and a local Chromium runtime. |
| Observability | Pinned `langsmith` SDK, nested workflow/Q&A traces, safe metadata, trace references, sampling, and export failure isolation. |

## Compatibility and environment decisions

The machine currently exposes Python 3.15.0, uv 0.13.8, Node 24.21.0, npm 11.19.0, Git 2.49.0, Docker CLI 29.8.2, and Compose v5.5.1. Only Python 3.15 appeared in the Python launcher list. Docker CLI inspection reported restricted access to its user configuration; engine readiness was not checked.

Use `uv` with an isolated Python 3.12 interpreter for the backend and a Python 3.12 Linux image for workers. Do not rely on the host's Python 3.15 package compatibility. Select the newest stable Angular release within the official compatibility table when scaffolding. The table currently lists Angular 22 with Node `^24.15.0` as one supported option, compatible with the installed Node version. Pin Angular CLI, framework, Material, TypeScript, and RxJS together after the first successful build. [Angular compatibility](https://angular.dev/reference/versions)

RQ documents Valkey 7.2 or newer as supported. Pin a supported Valkey image and matching Python client. Use Linux container workers for the primary Windows workflow; do not depend on native Windows fork behavior. [RQ compatibility](https://python-rq.org/docs/), [RQ workers](https://python-rq.org/docs/workers/)

The current Gemini candidate is `gemini-3.5-flash-lite` for chat and `gemini-embedding-001` for text embeddings. The public pricing page lists free-tier standard usage for both, and the chat model supports structured output. Leave both IDs configurable, recheck deprecation notices before implementation, and verify actual account quotas when a key is supplied. These are documentation checks, not successful live API checks. [Gemini pricing](https://aistudio.google.com/docs/pricing), [chat model capabilities](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite)

Use the Gemini Developer API explicitly rather than ambient Vertex AI credentials. Pass the configured API key directly to both integration clients. Implement against the current `google-genai`-based LangChain integration, not retired tutorials. [Chat integration](https://docs.langchain.com/oss/python/integrations/chat/google_generative_ai), [embedding integration](https://docs.langchain.com/oss/python/integrations/embeddings/google_generative_ai)

The official CALM 1.3 schema resource exists. Keep schema version and CLI package version independent, vendor the complete required reference bundle with provenance, and verify the installed CLI against it. Do not substitute a newer schema silently. [CALM 1.3 resource](https://calm.finos.org/release/1.3/meta/calm.json)

Commit a backend `uv.lock`, frontend `package-lock.json`, and tools `package-lock.json`. Pin container image versions, recording digests for reproducibility. Exact package patches and image digests are an outcome of Phase 1 resolution; this planning delivery does not invent unverified lockfiles.

## Repository layout to implement

```text
CALM-POC/
  frontend/                   # Angular app; core services, features, shared models
  backend/
    app/
      api/                    # Routers and public Pydantic schemas
      core/                   # Settings, logging, security, errors
      db/                     # Models, sessions, repositories
      services/               # Scan, event, artifact, and question services
      scanner/                # Retrieval, inventory, redaction, parsers, extractors
      dependency_graph/       # Typed model, builder, traversal, serialization
      rag/                    # Documents, chunking, embeddings, index, retrieval
      ai/                     # Gemini, quota control, retries, prompts, outputs
      workflows/              # State, routing, graph, nodes, diagram generation
      calm/                   # Mapping, official validation, patterns, rendering
      governance/             # Policies, rules, scoring
      observability/          # LangSmith setup, safe payloads, trace references
      workers/                # Queue, jobs, worker entry point, reconciliation
    .env.example
    pyproject.toml
    uv.lock
    Dockerfile
  architecture/               # Versioned CALM schemas, patterns, policy profiles
  samples/                    # Compliant and violating demonstration applications
  tools/                      # Pinned CALM and Mermaid Node dependencies
  scripts/                    # PowerShell local setup and service convenience commands
  data/                       # Ignored direct-mode state; named volumes in Compose
  docs/                       # Design, progress, contracts, decisions, demo guide
  .env.example
  .gitignore
  docker-compose.yml
  README.md
```

Create these modules when their phase adds working behavior. Do not fill the tree with empty implementations.

## Implementation phases and completion gates

Execute phases in order. Resolve dependency, import, and build problems within each phase before moving on. Add security controls alongside the code they protect; Phase 9 consolidates them. Add the initial Dockerfiles in Phase 1 and complete deployment behavior in Phase 9, matching the brief's task sequence.

### Phase 1: Reproducible foundation

**Brief tasks 1–3.** Scaffold the specified frontend/backend layers, configure Pydantic Settings, and establish dependency locks. Generate Angular without test artifacts. Add baseline Dockerfiles, Compose services, volumes, health probes, and the tools package. Define one configuration authority per mode, with process environment values overriding that mode's file.

Implement the provided environment contract, including Gemini and LangSmith placeholders, without constructing external clients at import time. Treat empty optional keys as unconfigured. Resolve paths against a known root; interpret direct-mode relative SQLite paths consistently. Add a readiness response that reports optional integrations separately. Supply only convenience commands that already work.

**Gate:** clean dependency resolution; backend imports and starts without keys; frontend production build passes; Compose configuration resolves. Record exact versions and any unavailable runtime checks.

### Phase 2: Durable asynchronous scans

**Brief tasks 4–5.** Implement Scan, ScanEvent, Finding, and Artifact persistence. Add optional trace metadata fields and resolved-commit provenance. Use a revision counter updated atomically with each state transition and event insert. Publish only after commit.

Implement `POST /scans`, list/detail, and RQ job submission with `scan_id` as job identity. A 202 means queue acknowledgement succeeded. On a definite enqueue failure, persist submission failure and return 503; on an uncertain acknowledgement, reconcile by job identity instead of silently enqueueing another job. Reconcile old queued rows without a live job and stale running rows against RQ registries/heartbeats. A worker checks and claims the persisted scan before executing.

Use two worker replicas with a shared cap of two running scans. Jobs accept IDs rather than serialized database sessions or graph contents. Keep RQ retries separate from Gemini retries; initially require a new scan for a failed scan instead of automatic whole-job retry. Timeouts/crashes become explicit failures with retained progress.

**Gate:** submission returns promptly; queue/API state agree; two independent jobs can run; API restart preserves scans; interrupted work can be reconciled. Use a temporary operational job only if necessary for queue startup verification, not a test suite or a claimed completed scan implementation.

### Phase 3: Evidence-first discovery

**Brief tasks 6–8.** Implement GitHub normalization, safe Git fetch, bounded inventory, secret redaction, project-root detection, parsers, extractors, and the internal graph.

Start with npm/Angular, Python/FastAPI, and Docker Compose signals, then complete the specified Maven, Gradle, Spring configuration, OpenAPI, and GitHub Actions readers before closing the phase. Parse Python with AST where useful, JSON/TOML structurally, XML with hardened parsing, YAML safely, and Gradle/TypeScript with bounded documented pattern matching. Resolve each signal to its owning monorepo component.

Restrict remote origins to canonical public `https://github.com/owner/repo.git`; disable interactive credentials, submodules, hooks, and external Git protocols. Pass argument arrays, validate refs, prevent option injection, and use a clean Git environment. Avoid unsafe checkout filters; verify Git's configuration for the pinned version. Reject escaping symlinks and skip binaries, excluded paths, secrets files, oversized files, and excess file counts.

Use shallow/no-checkout or sparse retrieval where practical, an overall fetch deadline, periodic directory-size checks, and container resource limits. Stop a retrieval when limits are exceeded; document that Git buffering prevents a perfectly exact pre-download byte cap. Never execute or install anything from the scanned repository.

Create stable component/edge IDs from normalized identities. Keep package, source, runtime, data-access, and deployment dependencies separate. Compose `depends_on` is deployment evidence; matching an actual endpoint/configuration provides additional runtime evidence. Libraries alone do not establish communication. Preserve `CONFIRMED`, `INFERRED`, and `UNKNOWN` with sanitized line-level evidence and commit-pinned GitHub links.

**Gate:** a public repository produces reproducible graph/evidence artifacts; unsupported technologies produce explicit partial coverage; graph queries preserve edge categories and cycles are checked only within configured categories. No raw secret is retained in snippets or logs.

### Phase 4: Bounded Gemini and ChromaDB integration

**Brief tasks 9–10.** Implement the dedicated RAG and AI modules. Select architecture-relevant sanitized files; chunk with provenance and bounded overlap. Store document IDs based on scan identity and content hash. Require a scan filter on every retrieval. Include embedding model/dimension in the collection identity so changing models cannot mix incompatible vectors. API and worker use one HTTP ChromaDB service. [Chroma integration](https://docs.langchain.com/oss/python/integrations/vectorstores/chroma)

Centralize Gemini construction, structured Pydantic outputs, timeouts, token budgets, and retries. Use one shared Valkey quota controller for API questions and all workers. Separate chat and embedding RPM/TPM/RPD, reserve estimated tokens before calls, reconcile reported usage, and count retries. Use expiring leases for the shared AI concurrency slot. If coordination is unavailable, skip external AI rather than bypassing the limits.

Disable nested SDK/integration retries. Allow an initial attempt and at most two transient retries with jitter, honoring `Retry-After` within the remaining wait/scan deadline. Invalid keys/models and exhausted daily quota stop AI work. Every attempted correction counts toward the same call budget. Bound outputs and total context. Shared quotas are conservative application controls; provider-side quotas remain authoritative.

Return explicit `NOT_CONFIGURED`, `DISABLED`, `SUCCESS`, `PARTIAL`, `RATE_LIMITED`, `UNAVAILABLE`, `INVALID_RESPONSE`, or `SKIPPED` states. Embedding failure disables semantic retrieval while graph-based results remain available. Never label lexical/graph fallback as semantic RAG.

**Gate:** no-key execution skips AI cleanly; Chroma outage and invalid configuration preserve deterministic results; when credentials become available, verify embeddings and structured chat separately. Record live calls as unverified until then.

### Phase 5: Real LangGraph workflow and LangSmith tracing

**Brief task 11 plus the LangSmith amendment.** Build StateGraph nodes over the services from earlier phases, then compile the actual pipeline. Separate routing from node work. Store bounded state and artifact/evidence references rather than entire repository contents. SQL records and artifacts remain authoritative; durable LangGraph checkpoint/resume is deferred for this PoC.

Route through fetch, inventory, deterministic scan, graph construction, conditional indexing/retrieval/enrichment, CALM mapping, validation, governance, optional review, diagrams, and persistence. Reject AI proposals with missing evidence/nodes or unsupported types. A grounded inference still stays inferred. Implement one deterministic CALM repair attempt, with no uncontrolled loops. [LangGraph control flow](https://docs.langchain.com/oss/python/langgraph/use-graph-api)

Export Mermaid from the compiled graph using its supported graph-visualization API. Render SVG/PNG locally; preserve `.mmd` and a warning on renderer failure. Add the pipeline stages progressively to the same graph as Phases 6–7 implement their real services; do not introduce placeholder nodes or report a full scan complete before required stages exist.

Add a dedicated observability module and a root `archlens.scan` trace created inside the RQ job. Nest workflow nodes, retrieval, embedding batches, Gemini calls, evidence validation, and fallbacks beneath it. The web request and job correlate through `scan_id`; do not assume tracing context survives a process boundary. Initialize and flush exporters in the worker execution process, with a bounded best-effort shutdown.

Store optional run IDs and SDK-derived trace URLs; expose an authenticated-account link in the UI when available. Trace metadata includes commit, profile, stage, AI status, counts, retry/fallback reason, and timings. Hide inputs/outputs initially, redact metadata/errors, and avoid public trace sharing. See the [detailed LangSmith plan](langsmith-observability.md) for current destination setup, safety boundaries, and the recruiter sequence.

**Gate:** workflow branching and its generated diagram match; traces are disabled without configuration; invalid tracing configuration cannot fail scanning. With a real LangSmith key, verify one root trace and nested child runs across the worker lifecycle. Live export remains unverified until that check.

### Phase 6: CALM representation and governance

**Brief tasks 12–15.** Map meaningful deployable components to official CALM nodes, interfaces, protocols, and relationships. Keep package details and evidence in separate graph/evidence artifacts. Preserve original evidence and unknown relationships rather than altering architecture to make validation pass.

Run official `calm validate` against the pinned local schema bundle, and against the three-tier pattern only for `THREE_TIER`. Capture exit status and JSON diagnostics separately for schema and pattern results. Keep `GENERAL` as default. Verify flags with the installed CLI; the documentation currently provides `-a`, `-p`, `-s`, `-f json`, and `-o`. [Official validation options](https://calm.finos.org/calm-cli/validate/)

Generate architecture documentation/images from the actual CALM file through official Docify. The documented local image route is `calm docify -a architecture.json -o <scan-output> --export-diagrams svg` (or `png`), with a local browser. Use a targeted architecture template and register the main image as `calm-architecture.svg/png`. Keep outputs isolated; do not clear directories outside a scan workspace. Label any custom Mermaid fallback separately. [Official Docify image export](https://calm.finos.org/calm-cli/docify/)

Implement rules ARCH-001 through ARCH-006: prohibited browser data access, configured architectural cycles, insecure external communication, redacted credential detection, required three-tier layers, and insufficient evidence. Model each rule's applicability and decision basis. Report `PASS`, `FAIL`, `UNKNOWN`, or `NOT_APPLICABLE`; missing evidence is not a pass. A frontend database REST gateway can demonstrate data-layer bypass; do not invent browser-to-native-PostgreSQL connectivity.

Compute compliance as `100 × PASS weight / (PASS + FAIL weight)` and coverage as `100 × (PASS + FAIL weight) / (PASS + FAIL + UNKNOWN weight)`. Exclude non-applicable weights. Return null for a zero denominator. Keep schema validity, pattern validity, score, and coverage separate. AI review cannot modify them.

If CALM remains invalid after one repair, preserve both original/corrected documents and diagnostics. Graph-based rules may still run on valid internal evidence, while CALM-dependent pattern checks remain not evaluated. Mark the scan partial/warned rather than claiming schema or pattern success.

**Gate:** supported architecture documents pass the official validator; an invalid document retains useful diagnostics; images derive from that document; scores explain their denominators and unknowns.

### Phase 7: Complete API and realtime recovery

**Brief tasks 16–17.** Finish typed versioned contracts, findings/artifacts/events, structured errors, and one WebSocket for all scan cards. The browser loads REST state, connects, reconciles again, and applies only newer revisions. On disconnect, poll active scans every ten seconds with bounded reconnection backoff; reconcile and stop redundant polling after recovery.

Persist status before Pub/Sub. Pub/Sub may lose messages; SQLite and REST repair missed revisions. Include recent completed scans during recovery so terminal transitions cannot vanish when active polling stops. Serve artifacts only through registered IDs/names tied to the scan, with containment checks and correct content types.

**Gate:** browser/API restart and missed events can be recovered entirely from REST; duplicate/out-of-order events do not regress cards; polling observes completion after a socket outage.

### Phase 8: Angular experience and architecture Q&A

**Brief tasks 18–19.** Implement a minimal light Material dashboard with repository/ref/profile/AI form, status filters, scan cards, stage-based progress, counts, warnings, and connection state. Keep business state in the Signals store and transport in dedicated services. Use RxJS/lifecycle cleanup for asynchronous streams.

Complete all nine detail areas: overview, CALM diagram, CALM JSON, verification, compiled workflow, dependencies/evidence, AI insights, architecture Q&A, and registered artifacts. Add an `Open LangSmith trace` action to the workflow area plus truthful tracing availability. Render SVG using an image resource rather than raw DOM injection or security bypasses.

Implement allowlisted question intents for technologies, database callers, external dependencies, cycles, policy failures, and detected patterns using graph facts first. For broader questions, retrieve only this scan's context and request a bounded structured answer. Validate evidence IDs before returning. Never run LLM-generated code, shell commands, SQL, or unrestricted graph queries.

Return `DETERMINISTIC`, `RAG_ENHANCED`, `INSUFFICIENT_EVIDENCE`, or `AI_UNAVAILABLE` with evidence, limitations, and an optional trace reference. Give each question a distinct ID and root `archlens.ask` trace correlated to `scan_id`. Use the shared AI quota controller and a 45-second total Q&A deadline, including waiting/retries.

**Gate:** dashboard and all detail areas work with deterministic results alone; supported questions work without Gemini; AI answers show citations; compiled workflow and discovered architecture are clearly distinct.

### Phase 9: Demonstration samples and complete local deployment

**Brief tasks 20–22.** Add the allowlisted `compliant-app` and `violating-app` inputs. These are manual demo applications, not automated test fixtures. The compliant sample contains Angular → FastAPI → PostgreSQL with evidence in source/configuration. The violating sample adds an external HTTP endpoint, a real service-call cycle, and an explicitly nonfunctional credential marker that is always redacted. Document expected rule applicability and uncertainty; do not promise 100% from unsupported observations.

Allow sample IDs through a development-only endpoint; never accept an arbitrary filesystem path. A sample scan copies an allowlisted directory to its isolated workspace and records a content digest/provenance rather than fabricating a GitHub commit. These sample applications are inspected, not executed by the scanner.

Complete CORS/WebSocket origin checks, path and ref validation, parser limits, redaction, artifact security, resource caps, cancellation/interruption cleanup, and dependency health behavior. Bind exposed services to loopback. Do not give the worker the Docker socket, host credentials, or a privileged runtime. Treat repository instructions as data in every prompt.

Complete Compose for frontend, backend, worker, Valkey, and ChromaDB. Use named local volumes for DB/artifacts/repos and a dedicated Chroma volume. Named volumes avoid putting the live SQLite WAL database in the current OneDrive-synced source directory. Both API and workers must see the same SQLite file and artifact paths.

Document a primary all-Compose route and a development route with Angular on Windows and backend/workers/infrastructure in Linux containers. Also support direct API/worker execution together under WSL2/Linux with consistent paths. Do not present a native Windows API plus container worker as supported until their shared database/file semantics have been manually verified.

Provide working PowerShell equivalents for setup/up/down/logs/backend/frontend/worker and optionally a Makefile. Default worker scale is two; scale must respect the configured shared scan cap. Normal shutdown preserves state; any volume deletion is an explicitly destructive cleanup command.

**Gate:** both sample IDs scan through the same pipeline as remote repositories after retrieval; two scans show independent progress; deployment survives restart; disabling Gemini or LangSmith leaves deterministic scans usable.

### Phase 10: Manual verification, documentation, and handover

**Brief tasks 23–25.** Complete the root/backend/frontend READMEs plus system design, LangGraph, API, CALM, governance, decisions, environment, troubleshooting, and interview guides. Keep `implementation-progress.md` accurate after every phase.

Record build/startup evidence, manual API/browser observations, expected sample findings, worker crash recovery, quota/fallback behavior, official validation, and image/artifact downloads. Verify only services accessible in the execution environment. No automated test files or frameworks.

Deliver exact working commands and pinned technology versions; a table of required/optional environment variables; actual final folder structure; known limitations; and a concise recruiter demonstration. Clearly separate local checks from live Gemini/LangSmith checks requiring credentials.

**Gate:** the brief's definition of done and the LangSmith extension are accounted for with observed results or explicit remaining gaps. Final completion requires working application behavior, not this planning document.

## Persistence and transport contracts

Keep SQL state compact; store large graph/evidence/CALM payloads in registered JSON artifacts.

| Record | Required content |
| --- | --- |
| Scan | ID, source kind/identity, requested ref, resolved SHA or sample digest, profile, execution status, stage, completed/skipped stages, revision, timestamps, warnings/errors, feature availability, summary, validation/governance results, optional trace references. |
| ScanEvent | Scan ID, unique event ID, monotonically increasing per-scan revision, stage/status/message, timestamp. Enforce `(scan_id, revision)` uniqueness. |
| Finding | Rule/version/profile, severity, status, description, recommendation, evidence IDs. |
| Artifact | Scan ID, artifact ID/type/name, relative path, MIME type, checksum, creation time, generator/provenance. |

Scan statuses remain `QUEUED`, `RUNNING`, `COMPLETED`, `COMPLETED_WITH_WARNINGS`, `FAILED`, and `CANCELLED`. Queue admission failure is a failed submission, not a successful queued scan. Optional-feature failures produce warnings and separate feature status; core retrieval failure produces `FAILED`. Persist terminal transitions exactly as observable state, while making no exactly-once execution guarantee.

| Method | Route under `/api/v1` | Behavior |
| --- | --- | --- |
| POST | `/scans` | Validate public GitHub input, persist, enqueue, return 202 plus scan/status URLs. |
| GET | `/scans` | Paginated active and historical scans, with filters. |
| GET | `/scans/{scan_id}` | Authoritative snapshot and revision, summary, feature status, trace references. |
| GET | `/scans/{scan_id}/events` | Durable events; support `after_revision` for recovery. |
| GET | `/scans/{scan_id}/findings` | Deterministic findings with evidence references. |
| GET | `/scans/{scan_id}/artifacts` | List only successfully registered artifacts. |
| GET | `/scans/{scan_id}/artifacts/{artifact_name}` | Download a registered artifact belonging to this scan. |
| POST | `/scans/{scan_id}/ask` | Bounded question, answer source, evidence, optional trace reference. |
| GET | `/health` | Liveness/readiness and separate optional service availability. |
| GET | `/samples` | Development-only allowlisted sample identities. |
| POST | `/scans/samples/{sample_id}` | Development-only sample submission; 202 with normal lifecycle. |
| WS | `/scans/events` | One browser connection multiplexing revisioned scan events. |

Define static routes before parameter routes. Start with the brief's scan request fields: `repository`, optional `ref`, `architecture_profile`, and `enable_ai`. API request flags can only reduce globally enabled capabilities, never override missing configuration or global disablement.

Required artifacts are `architecture.json`, `dependency-graph.json`, `evidence.json`, `calm-evidence-map.json`, `calm-validation.json`, `verification-report.json`, `calm-architecture.svg/png`, and `langgraph-workflow.mmd/svg/png`. Retain successful subsets on partial scans. Distinguish official CALM output, fallback drawings, AI review artifacts, and compiled processing workflow artifacts in metadata and UI.

## Verification and recruiter acceptance

| Scenario | Observable result required |
| --- | --- |
| Build and startup | Angular builds, API starts, infrastructure is reachable, no external keys required. |
| Queue submission | Prompt 202 only after enqueue acknowledgement; queue outage returns a truthful failure. |
| Concurrent scans | Two jobs progress independently and respect the shared concurrency limit. |
| Refresh/restart | Persisted active/completed cards return with revisions and downloadable results. |
| Socket outage | Polling completes the scan view; reconnect reconciles missed events. |
| Compliant sample | Expected components/relationships appear with evidence and applicable rule outcomes. |
| Violating sample | Deliberate issues produce meaningful findings; synthetic secret is redacted. |
| CALM validity | Official CLI/version and diagnostics are recorded; images match the saved architecture. |
| Workflow accuracy | Mermaid comes from compiled LangGraph; executed/skipped/fallback stages match progress. |
| RAG isolation | A question for one scan cites only that scan's evidence, including when two scans overlap. |
| AI degraded | Missing key, invalid model, quota, timeout, and unavailable Chroma preserve deterministic results. |
| Trace availability | Real nested LangSmith runs can be opened from the application after credentials are supplied. |
| Trace degraded | Disabled/invalid/unreachable LangSmith leaves workflow execution and Q&A functional. |
| Trace privacy | Default payloads hidden; metadata/errors sanitized; keys remain backend-only. |

Suggested recruiter sequence: run both samples, refresh mid-scan, inspect evidence and CALM validity, explain score versus coverage, inspect the generated workflow, open its LangSmith trace, show one grounded Q&A trace, and demonstrate an AI-disabled scan. Explain that local architecture evidence is durable even if the remote trace service is unavailable.

The first implementation action is Phase 1: resolve and lock dependencies, create the isolated Python runtime, and obtain successful backend startup/frontend build results. Live Gemini/LangSmith verification can wait until the user supplies credentials at handover.

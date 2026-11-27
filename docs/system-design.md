# System design

ArchLens is a single-user local application. Deterministic repository evidence is authoritative; AI enrichment and remote tracing are optional. See the [scope decision](decisions/0001-local-poc.md) for the implementation boundary.

```mermaid
flowchart LR
  Browser --> Angular[Angular and Nginx]
  Angular -->|REST and one WebSocket| API[FastAPI]
  API --> DB[(SQLite)]
  API --> Queue[(Valkey / RQ)]
  Queue --> Workers[Two Linux workers]
  Workers --> Graph[Compiled LangGraph]
  Graph --> DB
  Graph --> Files[(Repositories and artifacts)]
  Graph --> CALM[CALM CLI and Mermaid CLI]
  Graph --> Chroma[(Chroma HTTP server)]
  API --> Chroma
  Graph -. optional .-> Gemini
  API -. Q&A .-> Gemini
  Graph -. optional traces .-> LangSmith
  API -. Q&A traces .-> LangSmith
  Workers -->|persist then publish| Queue
  Queue -->|Pub/Sub| API
```

## Boundaries and persistence

The API validates requests, creates durable scan records, and enqueues work. Workers retrieve and analyze repositories independently of browser and HTTP lifetimes. SQLAlchemy models store scans, revisioned events, findings, and artifact registrations. Graphs, evidence, CALM, reports, and images are files addressed through the artifact registry.

SQLite uses WAL, foreign keys, and short transactions with a busy timeout. API and workers share the same local Docker volume. Chroma runs as one HTTP service with its own volume, avoiding multiple embedded writers. Valkey holds queue state, transient notifications, and shared AI/concurrency leases. SQLite and artifacts remain the result source of truth.

The internal Pydantic/NetworkX multigraph separates package, internal-source, runtime, data-access, and deployment dependencies. Its JSON can be reconstructed for queries. Vectors support retrieval; they are not the dependency graph. CALM represents supported architectural components and relationships, with evidence retained in a sidecar.

## Scan lifecycle

```mermaid
sequenceDiagram
  participant UI as Angular
  participant API as FastAPI
  participant DB as SQLite
  participant Q as Valkey/RQ
  participant W as Worker
  UI->>API: Submit repository
  API->>DB: Create scan and first event
  API->>Q: Enqueue scan ID
  API-->>UI: 202 after acknowledgement
  Q->>W: Execute job
  loop Workflow stages
    W->>DB: Commit state, revision and event
    W->>Q: Publish committed snapshot
    Q-->>API: Notification
    API-->>UI: WebSocket snapshot
  end
  UI->>API: Read persisted result and artifacts
```

A failed/uncertain enqueue is handled explicitly, using scan identity to avoid blindly duplicating work. Workers claim a scan once. Execution is not guaranteed exactly once. Stale-job reconciliation checks RQ state and execution age; interrupted scans become failed rather than resuming from a durable graph checkpoint. Retrying means submitting a new scan.

`COMPLETED` means processing finished; it does not mean governance passed. `COMPLETED_WITH_WARNINGS` retains partial coverage or optional-feature warnings. `FAILED` preserves available progress/artifacts. There is no public cancellation or retry endpoint.

## Realtime recovery

```mermaid
flowchart TD
  Load[REST snapshots on page load] --> Connect[Open one WebSocket]
  Connect --> Reconcile[Reconcile REST after connection]
  Reconcile --> Apply[Apply only newer revisions]
  Apply --> Lost{Disconnected?}
  Lost -->|yes| Poll[Poll active scans every 10 seconds]
  Poll --> Retry[Bounded reconnect backoff]
  Retry --> Reconcile
  Lost -->|no| Repair[Periodic REST reconciliation while active]
  Repair --> Apply
```

The Signals store owns scan state; REST and socket services own transport. Pub/Sub is best-effort, so refresh/reconnection must recover entirely from persisted state. Polling stops when no scans remain active.

## Trade-offs and safeguards

SQLite and NetworkX keep operations small; distributed SQL and Neo4j are future options for many users or cross-repository analysis. Background jobs avoid long-running HTTP requests. No NgRx, Kubernetes, hosted database, or production authentication is required.

Repository input is restricted to public GitHub, fetched with controlled Git arguments and environment. Scripts, package installs, builds, hooks, and recursive submodules are not executed by scanning. Inventory skips excluded trees, symlinks, binaries, credentials files, and oversized content. Redaction precedes persisted snippets and external AI context. Git resource limits are best-effort, not a perfectly exact download-byte cap.

Browser evidence/JSON is text, SVGs load as images, and artifact responses use restrictive headers. CORS/WebSocket origins are restricted to the configured frontend and its equivalent loopback host. This is a local PoC boundary, not an enterprise security guarantee.

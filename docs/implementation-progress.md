# Implementation progress and handover

Last updated: 27 November 2026.

The agreed deliverable is the working core local PoC plus documentation. The user reports that the application runs and that Google is returning rate-limit errors. Feature development is frozen; subsequent work should address concrete reported issues. No additional application builds, scans, live provider calls, or end-to-end reruns were performed for this documentation handover.

## Delivery status

| Area | Implemented/current status |
| --- | --- |
| Foundation | Angular/FastAPI monorepo, Python 3.12 isolation, typed settings, three dependency lockfiles, pinned tooling, Docker images and convenience commands. |
| Async persistence | SQLite/WAL, scan/event/finding/artifact records, queue admission, revisioned progress, two RQ workers, concurrency leases and stale-job recovery. |
| Discovery | Controlled public GitHub retrieval, bounded inventory, redaction, supported manifest/source readers, categorized graph and evidence artifacts. |
| AI/RAG | Structured Gemini integration, shared quotas, bounded retry owner, Chroma indexing/retrieval isolation, safe unavailable/partial states. Successful full live enrichment/RAG is not claimed verified. |
| Orchestration/tracing | Actual compiled LangGraph, conditional stages, generated workflow images, optional LangSmith scan/Q&A scopes and safe payload handling. Live LangSmith export remains unverified. |
| CALM/governance | Bundled official 1.3 schemas/license, CLI validation/pattern checks, Docify diagram source with local Mermaid SVG/PNG, six rules, weighted compliance and separate coverage. |
| API/realtime | Versioned endpoints, registered downloads, one WebSocket, revision handling and REST reconciliation/polling. |
| Frontend/Q&A | Scan form/cards, counters/filters, nine details tabs, evidence drill-down, deterministic factual answers and optional RAG synthesis. |
| Deployment | Working all-Compose stack with shared named volumes and two Linux workers. Direct host/WSL development is optional and not equivalently verified. |
| Documentation | README, operation/manual testing, system design, workflow, API, AI/RAG, CALM, governance, environment, tracing, interview guide and scope decision delivered. |
| Demonstration samples | Deferred. `samples/` contains documentation only; sample discovery currently returns no inputs. |

## Evidence already observed

- Python dependencies resolved in an isolated 3.12.16 environment; frontend/tools dependencies were installed with lockfiles.
- Angular production builds, backend startup/OpenAPI, and Linux image builds passed.
- Valkey and Chroma were reachable; two Linux workers executed two operational jobs concurrently.
- Manual persistence checks confirmed ordered revisions, one successful claim, duplicate-claim rejection, and terminal state retention.
- A public repository produced architecture/evidence artifacts. The real Docker API accepted a scan with HTTP 202 in an observed 0.157 seconds, then published worker progress and completed processing. This is one observation, not a performance benchmark.
- Official CALM CLI 1.74.2 validated schema 1.3 and the selected pattern. Architecture/workflow SVG and PNG files and JSON/report downloads were generated.
- Browser checks observed persisted cards, nine tabs, a loaded architecture image, six governance findings, a deterministic answer with evidence, refresh restoration, and no page errors.
- Supplied credential names resolved as configured after adding `GOOGLE_API_KEY`, `LANGCHAIN_API_KEY`, and `LANGCHAIN_PROJECT` aliases. Secret values were not displayed.
- The user subsequently reported successful application operation and Google rate limiting.

## Boundaries and unverified behavior

Do not claim successful live Gemini enrichment, real-embedding semantic answers, or LangSmith ingestion from configuration alone. Detailed forced WebSocket-outage recovery, hard worker-crash recovery, every unsupported language case, and all possible failure paths have not been exhaustively exercised. Recovery and fallback mechanisms are implemented; broader verification is user-led.

The original brief's complete definition of done is not claimed fulfilled: the demo applications and automated testing are outside the current handover. Automated tests were explicitly excluded from this stage. No private-repository support, production authentication, durable LangGraph checkpoint resume, or distributed deployment is provided.

## Decisions retained

- Existing workspace is the monorepo root; the product name is ArchLens.
- SQLite/artifacts use a shared Docker volume rather than separate API/worker state or a live OneDrive-synced database.
- NetworkX is authoritative for graph queries; Chroma supplies semantic context.
- AI failures do not invalidate deterministic results or change governance scores.
- CALM schema validity differs from pattern applicability, policy compliance, and coverage.
- Native Docify image export timed out locally; official widget source plus local Mermaid rendering is the documented implementation.
- Root `.env` configures Compose; `backend/.env` configures direct development. Environment edits require container recreation.
- No paid fallback or extra infrastructure was added to handle Google's quota errors.

Use [the manual guide](local-run.md) for operation and issue reporting. [The original plan](implementation-plan.md) is historical; [the accepted scope decision](decisions/0001-local-poc.md) records the current boundary.

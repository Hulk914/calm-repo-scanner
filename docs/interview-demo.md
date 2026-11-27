# Interview demonstration

## Elevator pitch

ArchLens discovers architecture from public repository evidence, represents it as FINOS CALM, and applies explainable governance rules. Gemini adds optional grounded enrichment and repository Q&A, while LangGraph makes processing explicit and LangSmith makes its execution inspectable. The application remains useful when AI quotas are unavailable.

## Suggested demonstration

1. Start the [local stack](local-run.md). Explain the browser/API/queue/worker boundary and shared persistence.
2. Open a previously completed public-repository scan as a reliable baseline. Use a small supported repository for fresh work; results depend on its current commit and static coverage.
3. Start a second scan while one runs. Explain that 202 is queue admission, not completed analysis, and that the browser does not own job lifetime.
4. Refresh and show restored cards/revisions. Describe WebSocket delivery as best-effort with REST reconciliation.
5. Open components and evidence; inspect a commit-pinned source link and a sanitized excerpt. Explain package dependency versus runtime communication.
6. Show `architecture.json`, official schema/pattern diagnostics, and the CALM diagram. Explain that the diagram definition comes from official Docify and is rendered locally.
7. Compare policy findings, compliance score, and coverage. Point out unknowns rather than claiming full reconstruction or security assurance.
8. Show the workflow diagram generated from the compiled graph, completed/skipped stages, and persisted events.
9. Ask a factual database/technology question. Its deterministic answer is available without Gemini.
10. If quota allows, demonstrate an indexed AI-enabled scan and a grounded open-ended question. Otherwise show the explicit rate-limit/unavailable state and retained deterministic results.
11. If traces are actually visible, open the configured LangSmith project and inspect scan/question roots by scan ID. Do not present configured credentials or a local run ID as proof of successful trace ingestion.
12. Download an architecture/report artifact and describe future drift/CI integration.

The compliant/violating local demo applications were deferred. Do not promise sample buttons or known fixed scores. Do not rely on live AI during the interview while Google is rate limiting; the fallback behavior is itself a useful design discussion.

## Decisions to explain

| Question | Concrete answer |
| --- | --- |
| Why deterministic first? | Libraries/configuration and source evidence constrain inference; an LLM is not an authoritative architecture parser. |
| Why Chroma plus NetworkX? | Vectors find context; an explicit categorized graph supports dependency questions and governance. |
| Why SQLite? | Single-user local scope, shared local volume, WAL and short transactions; distributed deployment would need different persistence. |
| Why RQ? | Small independent worker setup rather than long HTTP requests or a larger orchestration platform. |
| Why LangGraph? | Actual typed workflow, conditional optional stages, bounded correction, and a generated workflow diagram. |
| Why CALM? | Standard machine-readable architecture and official validation/documentation tooling. Validity still differs from quality. |
| Why LangSmith? | Optional inspection of nested execution and model behavior; no dependency on hosted execution. |
| What happens on quota failure? | Bounded retries, explicit feature status, no paid fallback, and preserved deterministic results. |

## Files to study

- [Workflow and routing](../backend/app/workflows/graph.py), [worker lifecycle](../backend/app/workers/tasks.py).
- [Discovery](../backend/app/scanner/discovery.py), [graph models](../backend/app/dependency_graph/models.py).
- [CALM mapper](../backend/app/calm/mapper.py), [validator](../backend/app/calm/validator.py), [renderer](../backend/app/calm/renderer.py).
- [Policy/scoring](../backend/app/governance/policy_engine.py), [policy configuration](../architecture/policies/default-rules.yaml).
- [AI gateway](../backend/app/ai/llm_client.py), [shared limiter](../backend/app/ai/rate_limiter.py), [RAG](../backend/app/rag/indexer.py).
- [Q&A](../backend/app/services/question_service.py), [tracing](../backend/app/observability/tracing.py).
- [Frontend state/recovery](../frontend/src/app/core/state/scan-store.service.ts).

Keep claims limited to observed behavior. Static analysis is partial; automated tests, private repositories, durable workflow resume, and production authentication are future work.

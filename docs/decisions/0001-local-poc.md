# Local PoC scope and architecture decision

Status: accepted for the current handover, 27 November 2026.

Build a credible local architecture discovery/governance application using the supplied stack, with LangSmith added at the user's request. Prefer a demonstrable flow over production infrastructure.

Use Angular/FastAPI, two Linux RQ workers, Valkey, SQLite, one Chroma HTTP server, NetworkX, LangGraph, Gemini, official CALM tooling, and local Mermaid rendering. Keep deterministic results independent of model quotas and hosted tracing. Separate scan processing status from architecture policy results.

SQLite/WAL and graph JSON are sufficient for single-user scope. Postgres, Neo4j, distributed orchestration, enterprise authentication, and hosted deployment would add operational work without improving the current demonstration enough to justify it.

The official Docify widget produces the architecture diagram definition; Mermaid CLI renders its images after native Docify export timed out locally. Preserve explicit provenance rather than calling a custom drawing an official native export.

The user requested no automated tests, later moved validation to manual operation, and then froze feature development while documentation was completed. Accordingly, the two demo applications, deeper static analysis, and further reliability exercises remain deferred. Google rate limiting is documented rather than addressed with additional infrastructure or provider switching.

Consequences: the current deliverable is a documented, working core PoC with clear partial-analysis/AI-unavailable states. It is not the full original production-like backlog. Changes should respond to concrete reported issues; routine end-to-end reruns and speculative feature additions are outside the current scope.

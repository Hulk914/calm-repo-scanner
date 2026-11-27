# LangGraph workflow

`backend/app/workflows/graph.py` builds the actual StateGraph. Each guarded node checks the scan deadline, persists its current stage, runs a service, then records stage completion. Completed stage execution does not establish successful AI output; check per-feature status and warnings.

The following is a readable summary. The application artifact `langgraph-workflow.mmd` is generated from `compiled.get_graph().draw_mermaid()` and remains the authoritative diagram of the executable graph.

```mermaid
flowchart TD
  Fetch --> Inventory --> Discover --> BuildGraph
  BuildGraph --> AI{Scan AI enabled and configured?}
  AI -->|yes| Index
  AI -->|no| Fallback
  Index --> Usable{Chunks indexed and enrichment enabled?}
  Usable -->|yes| Enrich
  Usable -->|no| Fallback
  Enrich --> CALM
  Fallback --> CALM
  CALM --> Validate
  Validate --> Valid{Schema invalid?}
  Valid -->|yes| Repair[One representational repair and revalidation]
  Valid -->|no| Governance
  Repair --> Governance
  Governance --> ReviewEnabled{AI review enabled and configured?}
  ReviewEnabled -->|yes| Review
  ReviewEnabled -->|no| Diagrams
  Review --> Diagrams --> Persist
```

State contains scan identity, resolved provenance, repository location, supported file names, bounded graph/evidence, feature results, warnings, and deadline. It does not retain the entire repository text or provider client objects. Concurrent scans have independent graph state.

Enrichment can propose missing relationships. Accepted proposals must reference existing nodes/evidence, use supported categories, and pass independent source/target support checks. Accepted AI edges remain `INFERRED`; they cannot replace a confirmed edge. Citation checks are grounding safeguards, not proof of semantic correctness.

CALM repair is bounded to one safe representation correction. It retains the original architecture and first diagnostics, without altering discovered topology to force success. Graph-based governance can still run when CALM validation fails or is unavailable; CALM-dependent checks remain separate.

Mermaid source is preserved even if image rendering fails. Architecture diagrams describe the scanned repository; the LangGraph diagram describes ArchLens processing. Both are generated locally. SQL events/artifacts provide durable results; there is no durable LangGraph checkpoint/resume or autonomous agent tool execution.

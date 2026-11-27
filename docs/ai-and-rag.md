# AI and retrieval

AI is optional enrichment of deterministic evidence. The central gateway uses `langchain-google-genai` for Gemini Developer API chat and embeddings; provider/model selection is explicit and there is no automatic paid fallback. The user currently reports Google rate limiting. Full successful live enrichment, embedding-backed retrieval, and advisory review are not claimed verified.

```mermaid
flowchart LR
  Files[Selected static evidence] --> Redact[Sanitized evidence windows]
  Redact --> Chunk[Bounded chunks with provenance]
  Chunk --> Embed[Budgeted Gemini embeddings]
  Embed --> Chroma[Scan/model-isolated Chroma collection]
  Question --> Facts[Allowlisted graph lookup]
  Facts -->|broader question| Retrieve[Retrieve this scan's context]
  Chroma --> Retrieve
  Retrieve --> Gemini[Structured grounded synthesis]
  Gemini --> Check[Validate evidence references]
```

Indexing prioritizes endpoint/configuration, service, route, and framework evidence rather than embedding the whole clone. Defaults are 1,500-character chunks, 150-character overlap, up to 100 chunks, and five retrieved matches. Each document retains scan/repository/commit, file and line provenance, category, evidence ID, and content hash.

Collections include scan identity and a hash of embedding model plus 768-dimensional output configuration. Retrieval also requires a scan filter and checks returned ownership. Content hashes skip already indexed IDs within that scan. This is graph-enhanced RAG, not Microsoft's GraphRAG framework or a vector substitute for NetworkX.

Enrichment, review, and answers use Pydantic structured outputs. Prompts treat files, comments, retrieved text, and questions as untrusted data. There is no LLM-generated code execution, unrestricted graph query, or tool execution. Evidence validation rejects invalid references, but valid references alone do not prove a recommendation's meaning is correct; humans should inspect important inferences.

## Budgets, retries, and rate limits

Valkey coordinates request/token/daily budgets and expiring concurrency leases across API questions and workers. Shipped application defaults are chat 2 requests/minute, embeddings 5 requests/minute, and one simultaneous AI call. These are local budgets, not statements of Google's account quota. Retry attempts consume budget too.

The gateway owns retries: an initial attempt plus at most two transient retries, with jitter, bounded delay, timeout, and remaining deadline. In the pinned Google chat integration, `max_retries=1` means one SDK attempt; using zero would restore SDK defaults. The embedding adapter similarly sets a single SDK attempt. Nested provider retries are avoided.

| State/category | Interpretation |
| --- | --- |
| `DISABLED`, `NOT_CONFIGURED` | Globally/per-scan disabled or missing credentials. |
| `RATE_LIMITED` | Provider throttling or inability to obtain local quota within the allowed wait. |
| `DAILY_BUDGET_EXHAUSTED` | Application daily cap. |
| `DAILY_QUOTA_EXHAUSTED` | Provider daily exhaustion recognized from its error. |
| `PARTIAL` | Some optional work succeeded; inspect indexing/review status and warnings. |
| `INVALID_RESPONSE` | Structured output or grounding checks failed. |
| Context/call/deadline budget errors | A local bound prevented further optional processing. |

`Retry-After` is honored only within configured wait/delay bounds. Recognized daily exhaustion and non-transient errors do not cause endless retries. Invalid keys/models do not trigger a provider switch. Raising an application budget cannot raise a provider quota; increasing retries can waste the same limited allowance. For now, leave the limits as configured, try again when allowance is available, or run with the scan AI toggle off.

When embeddings fail, previously indexed batches may remain usable; otherwise semantic retrieval is unavailable. Graph discovery, CALM, governance, artifacts, and factual Q&A continue. `RAG_ENHANCED` is returned only for successful synthesis with retrieved evidence; graph-only or unavailable responses are labeled separately.

The pinned Chroma client uses a small isolated transport-timeout adapter because its default HTTP session has no timeout option exposed by this integration. Client initialization and provider/library behavior remain PoC limitations. The question endpoint separately bounds response waiting; the scan has a worker-level execution timeout.

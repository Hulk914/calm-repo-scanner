# API contracts

Base path: `/api/v1`. Interactive schemas are available at [Swagger](http://localhost:8000/docs); the generated OpenAPI document is `/openapi.json`. All scan IDs are UUIDs.

| Method | Path | Contract |
| --- | --- | --- |
| POST | `/scans` | Validate public GitHub input, create state, enqueue, return 202. |
| GET | `/scans` | Recent scans; `limit` 1–100, `offset`, optional exact status. Offset zero without a status also includes active work. |
| GET | `/scans/{id}` | Authoritative scan snapshot, revision, feature statuses, summary, validation/governance, optional trace reference. |
| GET | `/scans/{id}/events` | Up to 500 ordered persisted events after optional `after_revision`. |
| GET | `/scans/{id}/findings` | Deterministic rule results in an `items` array. |
| GET | `/scans/{id}/artifacts` | Successfully registered artifacts in an `items` array. |
| GET | `/scans/{id}/artifacts/{name}` | Registered file belonging to that scan; `download=true` requests attachment disposition. |
| POST | `/scans/{id}/ask` | Question with answer source, evidence, limitations, and optional trace. |
| GET | `/health/live` | API liveness, without provider calls. |
| GET | `/health` | Core readiness plus optional Chroma/AI/tracing configuration. |
| GET | `/samples` | Currently an empty `items` array; demo applications are deferred. |
| POST | `/scans/samples/{sample_id}` | Allowlisted sample only; currently 404 because inputs are absent. |
| WS | `/scans/events` | One multiplexed browser connection. |

Scan request:

```json
{"repository":"fastapi/full-stack-fastapi-template","ref":null,"architecture_profile":"GENERAL","enable_ai":false}
```

The repository may also be a canonical HTTPS GitHub URL. Profiles are `GENERAL` or `THREE_TIER`; a request cannot override globally disabled/missing AI configuration.

Successful admission returns HTTP 202:

```json
{"scan_id":"<uuid>","repository":"owner/repository","status":"QUEUED","status_url":"/api/v1/scans/<uuid>"}
```

An enqueue failure returns 503 rather than falsely acknowledging success. A retained record may describe failed or uncertain admission; inspect recent scans before resubmitting. Unknown scans/artifacts return 404; invalid fields/UUIDs return 422. Queue errors use a structured `detail`, while request validation/unexpected errors use an `error` object. Raw provider exceptions and credentials are not public error contracts.

WebSocket messages have type `connected`, `heartbeat`, or `scan`; the latter includes a full committed `scan` snapshot with `id`, `revision`, `status`, `stage`, and `message`. Ignore duplicate/stale revisions and reconcile through REST after connecting. Events are not a guaranteed delivery log.

Question request:

```json
{"question":"Which services use a database?"}
```

Responses use `DETERMINISTIC`, `RAG_ENHANCED`, `INSUFFICIENT_EVIDENCE`, or `AI_UNAVAILABLE`. Questions are bounded to 2,000 characters by the public schema and a configurable response deadline. Factual graph queries remain available without Gemini; open-ended synthesis requires indexed evidence and available AI.

Artifact names are registry entries, never arbitrary filesystem paths. JSON, SVG, PNG, and Mermaid/text use appropriate MIME types. A health result of `CONFIGURED` only means credentials/settings were supplied; it is not a live provider authentication or quota check.

# Governance rules and scoring

`architecture/policies/default-rules.yaml` contains profiles, rule labels/severities, cycle dependency categories, and score weights. `backend/app/governance/policy_engine.py` implements the checks. Configuration supports the shipped scope; it is not a general policy language.

`GENERAL` is the default. `THREE_TIER` additionally prohibits direct frontend data-layer access and asks for evidence of frontend → service → database connectivity. Both shipped profiles check external HTTP, cycles, and credential patterns.

| Rule | Severity | Current behavior |
| --- | --- | --- |
| ARCH-001 | HIGH | Under the prohibiting profile, fails on a discovered frontend `DATA_ACCESS` edge. Otherwise not applicable. |
| ARCH-002 | MEDIUM | Checks configured runtime/internal-source categories for cyclic component groups; reports a representative cycle per group. |
| ARCH-003 | HIGH | Flags explicit external HTTP edges; internal service destinations and recognized local/private endpoints are excluded. |
| ARCH-004 | CRITICAL | Flags likely credential patterns found in scanned text; snippets are redacted. A pass only describes the supported matcher scope. |
| ARCH-005 | MEDIUM | Under three-tier, passes when required layers and connections are supported; insufficient static evidence returns unknown. Otherwise not applicable. |
| ARCH-006 | LOW | Reports unknown when components lack sufficient confidence or frontend runtime connectivity; it is not exhaustive runtime coverage. |

Statuses are `PASS`, `FAIL`, `UNKNOWN`, and `NOT_APPLICABLE`. Findings include description, recommendation, severity, evidence references, and policy version. A detected cycle is assessed under these configured categories, not a universal claim that every callback or cycle is an architectural error.

Weights are CRITICAL=10, HIGH=5, MEDIUM=3, LOW=1:

```text
Compliance = 100 × passed weight / (passed + failed weight)
Coverage   = 100 × (passed + failed weight) / (passed + failed + unknown weight)
```

Non-applicable rules are excluded. Unknown rules are never counted as passes. A zero denominator returns null rather than 100%. For illustration, passed weight 5, failed weight 10, and unknown weight 3 yield 33.3% compliance and 83.3% coverage.

CALM schema validity, pattern validity, policy status, compliance score, and coverage are separate results. High compliance with low coverage is weak evidence. Credential-pattern matches can include nonfunctional examples in source or documentation and require human interpretation. A high score does not establish complete architectural correctness or security.

AI recommendations are advisory artifacts. They cannot change formal results or the score. The complete result is saved in `verification-report.json`; rule findings are also persisted in SQLite.

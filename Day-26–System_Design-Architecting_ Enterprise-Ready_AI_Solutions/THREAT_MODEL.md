# Security threat model

## Scope and assumptions

This is a design exercise using synthetic sample data. The local POC has no
login, tenant boundary, durable audit log, or external tool connection. Do not
expose it to a network or use real customer data. Threats below describe the
production target, not controls all implemented by this sample.

## Assets

- Customer requirements, architecture details, and contact-center configuration.
- Tenant-specific knowledge, source permissions, and source provenance.
- Identity tokens, model credentials, and CXone integration credentials.
- Drafts, approval records, audit events, and change plans.
- Service availability, model budget, and customer trust.

## Trust boundaries

1. Browser/customer user to API.
2. One customer tenant to another tenant's data.
3. User-controlled brief and retrieved documents to system instructions/model.
4. Application to model provider and vector/search service.
5. Human approval service to privileged integration adapter.
6. Integration adapter to customer CXone tenant.
7. Build pipeline and third-party dependencies to deployed artifacts.

## Threats and controls

| Threat | Example impact | Primary controls | Residual risk |
| --- | --- | --- | --- |
| Prompt injection in brief or documents | Model ignores intended task, invents or reveals data | Treat all user/retrieved text as data; isolate instructions; source allowlist; output checks; adversarial evals | Model may still follow malicious content |
| Cross-tenant retrieval | Customer A receives Customer B content | Tenant identity from trusted auth; ACL filter before retrieval; tenant-scoped indexes/keys; negative isolation tests | Misconfigured source ACL or index filter |
| Sensitive data sent to model/logs | PII or secrets exposed to provider or observability | Data minimization/classification; approved region/provider; redact logs; retention controls; DLP | Classification errors and provider-side retention |
| Unauthorized tool execution | Attacker or model changes contact-center config | No direct model tool authority; explicit allowlist; separate adapter; least-privilege identity; approval bound to plan hash; recheck at execution | Stolen service credential or workflow bug |
| Approval spoofing/replay | Reuse an old approval for a different plan | Identity-derived reviewer; expiry; proposal version and plan hash; idempotency; one-time state transition | Compromised reviewer identity |
| Hallucinated product capability | Bad design causes delay or outage | Versioned approved knowledge; citations; uncertainty labels; architect review; unsupported-claim evaluation | Source may be outdated or incomplete |
| Denial of wallet/service exhaustion | Huge brief, repeated requests, large context | Request/token limits; per-user/tenant quotas; concurrency controls; budgets; rate limiting; queue limits | Distributed abuse or cost spikes |
| Dependency or workflow compromise | Malicious package or altered build artifact | Lock files/hashes; dependency audit; minimal permissions; pinned actions by SHA in production; artifact provenance | Zero-days and upstream compromise |
| SSRF/tool abuse | Model-controlled URL reaches internal service | No arbitrary URL tool; egress allowlist; fixed adapter destinations; network segmentation | Allowlist/configuration mistakes |
| Inadequate auditability | Cannot establish who approved a change | Append-only protected audit events, correlation IDs, clock sync, retention policy | Logging gaps or overly sensitive logs |
| Sensitive error leakage | Stack trace reveals identifiers or secrets | Safe external error messages; protected detailed logs; redaction tests | Novel error paths |

## STRIDE summary

- **Spoofing:** forged/replayed identity or reviewer approval.
- **Tampering:** altered knowledge, proposal, plan, or build artifact.
- **Repudiation:** missing approval/audit trail.
- **Information disclosure:** tenant leakage, sensitive logging, model egress.
- **Denial of service:** excessive requests, retrieval, or model consumption.
- **Elevation of privilege:** model/tool reaches high-impact CXone operations.

## Required production gates

1. Threat model and data-flow review with the customer security owner.
2. Authentication, role/tenant authorization, and isolation tests.
3. Threat-focused evaluations for injection, leakage, unsupported claims, and
   unsafe tool requests.
4. Explicit data-processing agreement, region, retention, and provider review.
5. Approval and execution separation; no model-generated direct writes.
6. Security review of MCP/tool schemas and adapter credentials.
7. Rate limits, incident response, audit retention, backup, and recovery test.

The sample's reviewer field is caller-supplied and therefore **not proof of
identity**. Production must derive identity from a verified authentication
token and authorization policy.

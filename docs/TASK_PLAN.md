# TASK_PLAN.md
# Phase 3 — Task Decomposition & Execution Plan

## 1. Purpose

This document decomposes the Audit Log Service assessment into actionable engineering tasks, records task dependencies and execution order, and defines completion criteria. It is a planning artifact; it does not mean that implementation has started or that proposed architecture decisions are final.

The engineer owns task selection, design approval, implementation, testing, and final acceptance. AI may assist within explicitly scoped tasks.

## 2. Planning Principles

1. Implement the mandatory assessment scope before optional enhancements.
2. Complete and validate Scenario A before extending the service for Scenario B.
3. Resolve security- and integrity-sensitive design questions before implementation.
4. Keep each task small enough to review, test, and commit independently.
5. Every implementation task must have intent, context, constraints, and acceptance criteria.
6. Do not accept AI-generated code without understanding, running, and reviewing it.
7. Preserve authentic Git history and record material AI assistance in the repository.

## 3. Scenario A — Greenfield Core Audit Log Service

| ID | Task | Work / Output | Dependencies | Completion criteria |
|---|---|---|---|---|
| A-01 | Project foundation | Create repository structure, Python environment, FastAPI application entry point, configuration, dependency management. | None | Application starts locally; configuration is loaded safely; setup is documented. |
| A-02 | Database foundation | Configure SQLAlchemy engine/session and database connectivity. | A-01 | Application can connect to the configured database; session lifecycle is tested. |
| A-03 | Audit event data model | Define event fields, sequence/ordering strategy, current hash and previous hash storage. | A-02; architecture decision | Model represents all required event fields and integrity metadata. |
| A-04 | Database migrations | Configure Alembic and create/apply initial migration. | A-03 | A clean database can be created from migrations; migration status is clean. |
| A-05 | API schemas and validation | Define create-event, event-response, query and verification schemas. | A-03 | Required fields and invalid inputs are validated; API schema is documented. |
| A-06 | Canonical hashing utility | Define deterministic serialization and implement the selected hash algorithm. | A-03; hash design approval | Same logical event produces the same canonical bytes/hash; unit tests cover serialization edge cases. |
| A-07 | Append/write service and API | Persist a new event through the service layer and expose the write endpoint. | A-04, A-05, A-06 | Valid events are appended; API exposes no update/delete operation; errors are handled. |
| A-08 | Query service and API | Support filters for actorId, resourceType + resourceId, eventType, and from/to time range. | A-04, A-05 | Each filter and combinations of filters return the expected records. |
| A-09 | Pagination | Add deterministic pagination for large query result sets. | A-08; pagination design | Pages do not produce accidental duplicates or omissions under the documented consistency model. |
| A-10 | Chain verification service/API | Walk the chain and report intact status or the first inconsistent record and violation type; expose GET /audit/verify. | A-06, A-07; chain design approval | Valid chain passes; modified content, incorrect stored hash, and broken previous-hash link are detected. |
| A-11 | Scenario A automated tests | Add unit and API/database integration tests for write, query, filters, pagination, and verification. | A-07–A-10 | Automated test suite passes and covers normal, invalid, and failure cases. |
| A-12 | Direct-tampering validation | Modify a stored record directly in the database and call verification again. | A-10, A-11 | Test evidence shows the service detects the tampering and identifies the first inconsistency. |

### Scenario A acceptance gate

Scenario A is complete only when:
- Events can be written with eventType, actorId, resourceType, resourceId, structured payload, and timestamp.
- The timestamp policy is documented.
- The API does not expose update or delete operations for audit records.
- All required query filters and pagination work.
- Each stored record has its own content hash and the preceding record hash (or the defined genesis value).
- `GET /audit/verify` checks the full chain and reports integrity status; on failure it identifies the first inconsistency and violation type.
- Direct database modification is detected by verification.
- Automated tests and run instructions are available.

## 4. Scenario B — Retention, Redaction, and Bulk Export

| ID | Task | Work / Output | Dependencies | Completion criteria |
|---|---|---|---|---|
| B-01 | Retention policy definition | Define configurable retention window, eligibility rules, and operational trigger. | Scenario A; Phase 2 assumptions | Configuration and policy behavior are documented; unresolved policy questions are explicit. |
| B-02 | Archive/soft-delete design | Compare archive and soft-delete options; define storage, metadata, and chain continuity behavior. | B-01; architecture review | Selected approach and trade-offs are documented and approved by the engineer. |
| B-03 | Retention implementation | Implement the selected archive or soft-delete workflow. | B-02 | Eligible records are handled according to policy; active records remain queryable as designed. |
| B-04 | Archive-aware verification | Update verification to account for legitimately archived records without false-positive chain breaks. | B-03, A-10 | Verification passes for a valid chain containing archived records and detects unauthorized gaps/changes. |
| B-05 | Redaction scheme design | Evaluate ways to redact selected structured payload fields while preserving verifiability and privacy. | A-06; security/design review | Scheme, threat assumptions, key handling if applicable, trade-offs, and limitations are documented. |
| B-06 | Structured redaction implementation | Implement approved field-level redaction and its audit evidence. | B-05 | Only permitted fields are redacted; unrelated fields remain unchanged; sensitive originals are not exposed through the API. |
| B-07 | Redaction validation | Test chain verification, privacy behavior, unauthorized redaction, and failure cases. | B-06, A-10 | Tests demonstrate the chosen integrity/privacy properties and documented limitations. |
| B-08 | Export bundle design | Define self-contained export format and required chain metadata/proof. | A-06, A-10; design review | Recipient verification procedure and bundle contents are documented. |
| B-09 | Bulk export API | Export records selected by resourceId or actorId. | B-08, A-08 | Both selection modes produce a complete bundle in the documented format. |
| B-10 | Independent bundle verification | Provide/define verification logic usable by a recipient independently of the service database. | B-09 | Export alterations are detected using only the bundle and its included verification metadata. |

### Scenario B acceptance gate

- Retention window is configurable.
- Older records are archived or soft-deleted according to the documented policy.
- Verification does not falsely report a break for records legitimately archived under that policy.
- Selected structured payload fields can be redacted without invalidating the approved integrity scheme.
- Redaction trade-offs and limitations are documented.
- Export supports resourceId or actorId and contains sufficient metadata for independent verification.

## 5. Scenario C — Compliance Reporting

| ID | Task | Work / Output | Dependencies | Completion criteria |
|---|---|---|---|---|
| C-01 | Clarify business requirement | Define what counts as access to client account data; record questions, assumptions, and scope boundaries. | Phase 2 assumptions | A clarified requirement statement and assumptions are documented before coding. |
| C-02 | Report data contract | Define report fields and filters, such as actor, account resource, event type, timestamp, and time range. | C-01 | Report schema matches the clarified requirement. |
| C-03 | Compliance query | Implement query logic for relevant account-access events. | C-02, A-08 | Query returns only events matching the defined report criteria. |
| C-04 | Compliance report API | Expose the report endpoint and response schema. | C-03 | API returns the agreed report shape and handles invalid filters. |
| C-05 | Compliance tests | Test report filters, time boundaries, empty results, and relevant event types. | C-04 | Automated tests demonstrate expected report behavior. |
| C-06 | Scope and limitation record | Document implemented behavior, assumptions, exclusions, and why items were scoped out. | C-01–C-05 | Reviewer can trace the original ambiguous statement to decisions and implementation. |

### Scenario C acceptance gate

- The original ambiguous statement is preserved.
- Clarifying questions and assumptions are documented.
- The normalized requirement and technical design are documented.
- Implemented and out-of-scope items are justified.
- Tests validate the implemented report behavior.

## 6. Cross-cutting Engineering and Governance Tasks

| ID | Task | When | Completion criteria |
|---|---|---|---|
| ENG-01 | Unit testing | Alongside each implementation task | Core functions and edge cases have focused tests. |
| ENG-02 | Integration testing | After API/service slices | API, database, and service behavior work together. |
| ENG-03 | Error handling | During implementation | Invalid input and expected operational failures return controlled responses. |
| ENG-04 | Security review | Before accepting high-impact changes and before final validation | Secrets, sensitive data, unsafe access paths, and relevant threat scenarios are reviewed. |
| ENG-05 | Static analysis and linting | Per implementation milestone | Agreed lint/type/static checks pass or documented exceptions exist. |
| ENG-06 | Performance checks | After query, verification, retention, and export implementation | Important scale-related risks are measured or explicitly documented. |
| ENG-07 | API and setup documentation | As endpoints and setup evolve | A reviewer can install, run, and exercise the prototype. |
| ENG-08 | AI usage traceability | Throughout the project | Significant AI-generated, modified, and rejected contributions include rationale. |
| ENG-09 | Human review/sign-off | Before merging/committing high-impact changes | Engineer understands and approves design, code, tests, and security implications. |

## 7. Recommended Execution Sequence

1. Finish Phase 1 and Phase 2 documents and commit them.
2. Complete Phase 3 planning and commit this task plan.
3. Phase 4: architecture and design review, especially chain concurrency, canonicalization, retention, redaction, and export proofs.
4. Phase 5: database and API contracts.
5. Phase 6: project foundation.
6. Scenario A: A-01 through A-12, validating each vertical slice.
7. Scenario B: B-01 through B-10, after the core chain is stable.
8. Scenario C: C-01 through C-06, using the clarified requirement.
9. Cross-cutting quality gates continuously; final documentation and live-defense preparation.

Do not start B or C implementation before the relevant design and dependency gates are satisfied.

## 8. Standard Task Brief Template (for AI-assisted work)

Use this template before asking AI to help with an implementation task:

- **Task ID / Title:**
- **Intent:** What problem must be solved and why?
- **Requirement references:** Which assessment requirement IDs does this satisfy?
- **Technical context:** Relevant architecture, files, data model, and existing behavior.
- **Constraints:** What must not change? What is out of scope? What security/integrity rules apply?
- **Expected output:** Files, API behavior, tests, or documentation expected.
- **Acceptance criteria:** Observable conditions that prove completion.
- **Validation:** Commands, tests, manual checks, and failure scenarios.
- **AI contribution:** Generated / modified / rejected; rationale.
- **Human review:** What did the engineer inspect and approve?

## 9. Planning Risks and Design Gates

The following must be resolved in Phase 4 before implementation decisions are treated as final:

- Concurrent append behavior and sequence/hash-chain serialization.
- Global chain versus partitioned chains.
- Exact canonical event representation included in the hash.
- Genesis value and hash algorithm.
- Verification behavior when records are archived.
- Redaction scheme that balances privacy and tamper evidence.
- How an exported filtered subset can be independently verified.
- Pagination consistency and ordering.

The Phase 2 decisions are proposals until reviewed and approved during architecture design.

## 10. Definition of Done for Each Task

A task is not complete merely because code was generated. It is complete when:
1. The requirement and intended behavior are understood.
2. The implementation is reviewed by the engineer.
3. Relevant automated tests pass.
4. Negative and edge cases are considered.
5. Quality/security checks relevant to the task are performed.
6. Documentation and AI usage notes are updated where applicable.
7. The change is committed with a meaningful Git commit message.

## 11. Important Scope Boundary

Authentication, JWT, role-based authorization, frontend UI, notifications, and autonomous agent orchestration are not explicit mandatory requirements in the supplied assessment. Do not let these optional enhancements delay the required scenarios. Reconsider them only if time remains and the core acceptance gates are satisfied.

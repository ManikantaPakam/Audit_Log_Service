# Assumptions and Architecture Decisions

**Project:** Audit Log Service  
**Phase:** 2 - Ambiguity and Assumption Analysis  
**Status:** Implemented prototype decisions documented; remaining limitations identified.

## 1. Purpose

This document records the ambiguities identified in the assessment and the decisions made during implementation.

It distinguishes implemented decisions from unresolved requirements and prototype limitations.

## 2. Scenario A - Core Audit Log Service

| ID | Topic | Implemented Decision | Status |
|---|---|---|---|
| AMB-01 | Timestamp source | Server assigns the event timestamp in UTC. | Implemented |
| AMB-02 | Event type | Event type is accepted as a string; access classification uses configured patterns. | Implemented |
| AMB-03 | Payload | Structured JSON payload is stored in PostgreSQL JSONB. | Implemented |
| AMB-04 | Hash algorithm | SHA-256 is used. | Implemented |
| AMB-05 | Hashed content | Canonical JSON includes event ID, event type, actor, resource type, resource ID, payload, and normalized timestamp. | Implemented |
| AMB-06 | Genesis value | A fixed 64-character zero hash is used. | Implemented |
| AMB-07 | Concurrent writes | Chain-state row is locked using SELECT FOR UPDATE within a transaction. | Implemented |
| AMB-08 | Chain scope | One global audit chain is maintained. | Implemented |
| AMB-09 | Verification scope | Verification walks the complete chain. | Implemented |
| AMB-10 | Pagination | Limit/offset pagination is implemented. | Implemented |
| AMB-11 | Query ordering | Audit events are returned in ascending sequence order. | Implemented |
| AMB-12 | Tampering detection | Verification checks sequence continuity, previous hashes, content hashes, record hashes, and chain-state consistency. | Implemented |

### Additional implementation details

- Canonical JSON uses sorted keys and compact separators.
- UTF-8 encoding is used for hash input.
- Non-finite JSON numbers are rejected.
- Timestamps must be timezone-aware and are normalized to UTC.
- Event creation and chain-state updates occur within one database transaction.
- The chain-state row is locked to serialize sequence assignment.
- Audit events are exposed through create and query APIs; no audit event update/delete API is implemented.

## 3. Scenario B - Retention, Redaction, and Export

| ID | Topic | Implemented Decision | Status |
|---|---|---|---|
| AMB-13 | Retention duration | Configurable RETENTION_DAYS; default is 180 days. | Implemented |
| AMB-14 | Archive location | Archive state is stored as lifecycle metadata in the same PostgreSQL database. | Implemented |
| AMB-15 | Soft deletion | Events are marked ARCHIVED; original event records remain stored. | Implemented |
| AMB-16 | Archived-chain verification | Archived events remain part of the original hash chain and are included in verification. | Implemented |
| AMB-17 | Redaction scope | JSON Pointer paths identify payload fields to mask. | Implemented |
| AMB-18 | Original content | Original payload is preserved; API responses apply a redaction overlay. | Implemented |
| AMB-19 | Redaction cryptography | No cryptographic erasure or commitment scheme is implemented. | Partially implemented |
| AMB-20 | Export format | JSON export bundles are used. | Implemented |
| AMB-21 | Export subset proof | Bundle includes chain metadata for the complete sequence and selected event data. | Implemented |
| AMB-22 | Bundle tampering | Export verifier validates chain relationships, hashes, selected events, and bundle structure. | Implemented with limitations |

### Retention decision

The retention service identifies eligible events and inserts ARCHIVED lifecycle metadata.

It does not:
- Move events to external cold storage.
- Physically delete events.
- Remove archived events from the primary hash chain.

### Redaction decision

Redaction is an API-level masking overlay.

Original payloads remain unchanged in PostgreSQL. Verification uses the original stored payload.

Redaction metadata is stored separately and is not independently protected by the primary audit hash chain.

### Export decision

The export bundle contains selected events, chain proof, chain state, export filter, and verification scope.

The verifier can validate the exported proof and selected event consistency.

However, the bundle does not provide external issuer authentication, a digital signature, or an independent trusted checkpoint.

For redacted events, content hash recalculation from the masked payload is skipped because it differs from the original stored payload.

## 4. Scenario C - Compliance Reporting

| ID | Topic | Implemented Decision | Status |
|---|---|---|---|
| AMB-23 | Meaning of access | Configured event-type keywords identify account-access events. | Implemented with assumptions |
| AMB-24 | Actor identity | actorId identifies the actor. | Implemented |
| AMB-25 | Account identity | Account resources use resourceType and resourceId. | Implemented |
| AMB-26 | Reporting period | Time-range filters are supported. | Implemented |
| AMB-27 | Report contents | Reports include actor, resource, event type, timestamp, and outcome; raw payload is excluded. | Implemented |
| AMB-28 | Report filters | Date, actor, resource, event type, status, and pagination filters are supported. | Implemented |
| AMB-29 | Regulatory framework | No specific regulatory framework is assumed or certified. | Out of scope |
| AMB-30 | Report delivery | Reporting is exposed through an API. External regulator integration and authentication are not implemented. | Partially implemented |

### Compliance classification assumptions

The implementation recognizes account resource types:
- account
- client_account
- customer_account

Access event classification uses configured event-type keywords such as ACCESS, VIEW, and READ.

Outcomes are classified as:
- SUCCESS
- DENIED
- UNKNOWN

These are application-specific classification rules, not formal legal or regulatory definitions.

## 5. Working Requirement for Scenario C

A reviewer can retrieve account-access activity through an API using actor, resource, event type, time range, outcome, and pagination filters.

The report identifies relevant event metadata without returning raw event payloads.

This is the implemented prototype interpretation of the assessment statement. It is not a regulatory certification.

## 6. Scope Boundaries

The following are not implemented in the current prototype:

1. User authentication.
2. Role-based authorization.
3. External regulator identity integration.
4. Frontend user interface.
5. Email notifications.
6. External cold storage.
7. Physical or cryptographic erasure of redacted values.
8. Digital signatures and external trusted checkpoints.
9. Formal regulatory certification.

These items should be considered separately before production deployment.

## 7. Remaining Ambiguities and Risks

- Maximum permitted payload size and production payload limits require further definition.
- Exact event-type classification depends on application-specific conventions.
- Retention duration and legal hold requirements depend on the deployment context.
- Redaction metadata requires stronger independent integrity protection for higher-assurance use cases.
- Export issuer authenticity requires a trusted signing or checkpoint mechanism.
- Pagination and export performance require load testing at production scale.
- No specific jurisdiction or regulatory framework was supplied.

## 8. Traceability

Implementation decisions are reflected in the application services, database models, migrations, API routes, automated tests, and policy documents.

Review this document whenever implementation behavior or project scope changes.

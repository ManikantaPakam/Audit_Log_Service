# Risk Register

**Project:** Audit Log Service  
**Status:** Reviewed against the implemented prototype.

## 1. Purpose

This register identifies technical, security, integrity, privacy, and operational risks.

It records implemented mitigations and residual risks that remain open.

## 2. Risk Status Definitions

- **Mitigated:** An implementation control exists and relevant tests provide evidence.
- **Partially Mitigated:** Some controls exist, but important residual risks remain.
- **Open:** No sufficient implementation control or validation evidence exists.
- **Out of Scope:** The capability is not implemented in this prototype.

A passing test does not establish complete security or production readiness.

## 3. Risk Register

| ID | Risk | Implemented Mitigation / Evidence | Residual Risk | Status |
|---|---|---|---|---|
| R-01 | Concurrent writes produce duplicate sequence numbers or broken chain links. | Chain-state row locking with SELECT FOR UPDATE and transactional event creation. | Production concurrency/load testing is still required. | Mitigated |
| R-02 | Stored event content is modified directly. | Full-chain verification recalculates content and record hashes. | Database administrators or privileged attackers may modify data and potentially recompute the chain. | Partially Mitigated |
| R-03 | Audit event is physically deleted. | Sequence continuity and predecessor checks detect missing records. | Database-level permissions and external immutable backups are not established. | Partially Mitigated |
| R-04 | Different JSON serialization produces different hashes. | Canonical JSON uses sorted keys, compact separators, UTF-8, and deterministic timestamp normalization. | Future schema or serialization changes require compatibility controls. | Mitigated |
| R-05 | Sensitive data is exposed in API or export responses. | JSON Pointer redaction masks selected payload fields in API representations and exports. | Original values remain in PostgreSQL; redaction metadata is outside the primary chain. | Partially Mitigated |
| R-06 | Archived events cause false chain verification failures. | Archived events remain in the original chain and are included in verification. | External archive workflows are not implemented. | Mitigated |
| R-07 | Redaction changes content covered by the original hash. | Original payload remains unchanged; API masking uses an overlay. | No cryptographic erasure or independent redaction integrity proof. | Partially Mitigated |
| R-08 | Export bundle is modified. | Export verifier checks structure, chain relationships, hashes, selected event membership, and filter consistency. | No external digital signature or trusted issuer checkpoint. | Partially Mitigated |
| R-09 | Large queries or exports consume excessive resources. | Audit query APIs support limit/offset pagination. | Export loads events and selects matching records in application code; large-scale performance is not benchmarked. | Open |
| R-10 | Invalid or inconsistent timestamps affect reports and hashes. | Timezone-aware validation and UTC normalization are implemented; timestamp boundary tests exist. | External producers must follow the documented timestamp contract. | Mitigated |
| R-11 | AI-generated code introduces defects or insecure patterns. | Source review, automated tests, and engineering validation are used. | AI suggestions can still contain defects; human review remains necessary. | Partially Mitigated |
| R-12 | Secrets or sensitive data are exposed in source control or AI prompts. | Environment-based configuration and `.gitignore` protect `.env`; `.env.example` uses placeholders. | Developer handling and deployment secret management remain operational responsibilities. | Partially Mitigated |
| R-13 | Compliance reports omit relevant access events. | Configured account resource types, event keywords, filters, and integration tests are implemented. | Keyword-based classification may not cover every business event. | Partially Mitigated |
| R-14 | API or database permissions allow unintended mutation. | No audit event update/delete API is exposed. | Authentication, authorization, and database least-privilege hardening are not implemented. | Open |
| R-15 | Exported subset lacks enough context for chain verification. | Export includes chain proof for the full sequence and selected event data; bundle verifier validates consistency. | Proof authenticity is not anchored to an external trusted checkpoint. | Partially Mitigated |

## 4. High-Priority Residual Risks

The following risks require attention before production deployment:

1. R-02: Privileged database modification and chain recomputation.
2. R-03: Database-level deletion and lack of external immutable backups.
3. R-05: Original sensitive values remain stored after logical redaction.
4. R-07: Redaction metadata is not independently protected by the primary chain.
5. R-08: Export bundles have no external signature or trusted issuer checkpoint.
6. R-09: Large-scale export and query performance is not benchmarked.
7. R-13: Compliance event classification is based on application-specific keywords.
8. R-14: Authentication and role-based authorization are absent.

## 5. Implemented Quality Guardrails

- Transactional audit event creation.
- Chain-state row locking.
- Deterministic canonical JSON hashing.
- Full-chain verification.
- Sequence and predecessor validation.
- Timezone-aware timestamp validation.
- Separate test database configuration.
- Test database name validation using the `_test_db` suffix.
- Automated unit and integration tests.
- Environment-based configuration.
- `.env` excluded from Git tracking.

## 6. Production Risk Treatment Recommendations

Before production use:

- Implement authentication and role-based authorization.
- Restrict database privileges using least privilege.
- Establish immutable external backups.
- Add independent integrity protection for redaction metadata.
- Introduce signed export manifests or trusted external checkpoints.
- Benchmark large-scale queries, exports, and verification.
- Add monitoring, alerting, and incident response procedures.
- Define retention and legal-hold policies with the applicable organization.
- Perform security assessment and penetration testing.

## 7. Risk Register Maintenance

Update this register when:

- A new risk is discovered.
- An implementation control changes.
- New test evidence becomes available.
- A residual risk is accepted or mitigated.
- Deployment requirements introduce new security or compliance obligations.

Do not mark a risk as closed solely because an automated test passes.
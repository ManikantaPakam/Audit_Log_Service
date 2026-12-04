# Structured Payload Redaction Policy

## 1. Purpose

This feature masks selected fields from audit event API responses
without modifying the original audit event or its hash chain.

## 2. Design

Redaction metadata is stored separately in the
`audit_redaction_records` table.

The original `audit_events` record is never modified.

The following fields remain unchanged:

- payload
- content_hash
- previous_hash
- record_hash

## 3. JSON Pointer

Redaction paths use JSON Pointer notation.

Examples:

- `/email`
- `/account/accountNumber`
- `/users/0/email`

Nested dictionaries and array indexes are supported.

## 4. Multiple Redactions

Multiple redaction operations are allowed for one audit event.

All operations are applied cumulatively when building API responses.

Redaction records are append-only through the application API.

## 5. Hash Chain Integrity

The verification service reads the original payload stored in
the audit_events table.

Redaction overlays are applied only when returning event data
through the query API.

Therefore, redaction does not modify the original hash chain.

## 6. Security and Limitations

This implementation provides logical/API-level redaction only.

Original values remain stored in the database and may be accessible
to users with direct database privileges.

The redaction metadata table is not part of the primary audit hash chain.
Its integrity is not independently cryptographically verified.

The redacted_by field is a caller-supplied identifier.
Authentication and authorization are not implemented in this phase.

This implementation does not provide physical data erasure
or cryptographic erasure.

## 7. Future Improvements

- Authentication and RBAC for redaction operations.
- Independent cryptographic integrity protection for redaction records.
- Encryption of sensitive payload fields.
- Key destruction for cryptographic erasure where legally appropriate.
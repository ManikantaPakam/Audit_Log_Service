# Bulk Export Policy

## 1. Purpose

This document describes the bulk audit event export functionality and the integrity verification process implemented by the Audit Log Service.

The export mechanism allows authorized-by-application-filter selection of audit events using actor or resource identifiers. Authentication and authorization are not currently implemented.

## 2. Supported Export Filters

The export API supports exactly one non-empty filter:

- `actorId` — Select events associated with a specific actor.
- `resourceId` — Select events associated with a specific resource.

Providing both filters or neither filter is rejected.

## 3. Export Endpoint

```http
GET /api/v1/audit/export?actorId=user_101
```

Or:

```http
GET /api/v1/audit/export?resourceId=ACC-1001
```

## 4. Export Bundle Structure

The export bundle contains:

| Field | Description |
|---|---|
| bundleVersion | Export bundle format version |
| exportedAt | Export generation timestamp |
| exportFilter | Filter used to select events |
| totalEvents | Number of selected events |
| events | Selected audit events |
| chainProof | Hash-chain integrity evidence |
| chainState | Chain state information |
| verificationScope | Description of verification coverage |

The selected events include their available redaction metadata and masked payload representations.

## 5. Chain Proof

The chain proof contains the sequence and hash information required to validate the audit chain.

It includes:

- Sequence number
- Previous hash
- Content hash
- Record hash

The proof includes chain metadata for the complete sequence, while unrelated event payloads are excluded.

This allows the verifier to check chain continuity and record hash consistency without exporting every unrelated event payload.

## 6. Export Verification

Verification endpoint:

```http
POST /api/v1/audit/export/verify
```

The request body contains the exported bundle:

```json
{
  "bundle": {
    "...": "complete export bundle"
  }
}
```

The verifier checks:

1. Bundle structure and required fields.
2. Bundle version and total event count.
3. Export filter validity.
4. Chain state structure and hash formats.
5. Sequence continuity.
6. Previous hash relationships.
7. Record hash calculations.
8. Chain state consistency with the final proof entry.
9. Selected event uniqueness and membership in the chain proof.
10. Selected event hash information against the corresponding proof entry.
11. Selected events against the requested export filter.
12. Redaction metadata structure.

For selected events without redactions, the verifier recalculates the content hash using the exported payload.

For redacted events, the exported payload is masked and therefore differs from the original stored payload. Content hash recalculation from that masked payload is skipped.

## 7. Integrity Guarantees

The export verification process provides integrity evidence for:

- The exported chain proof.
- Sequence continuity.
- Hash relationships.
- Selected event membership.
- Selected event consistency with the proof.

The proof allows detection of inconsistencies in the exported data.

## 8. Limitations

The following limitations apply:

- The export bundle does not contain an external digital signature.
- There is no independent trusted checkpoint or external issuer authentication.
- The verifier cannot establish who originally generated or issued a bundle.
- Content integrity of unselected event payloads is not independently recalculated because those payloads are not exported.
- For redacted events, the original payload is not available in the bundle for content hash recalculation.
- Export currently loads audit events and performs selection in application code; large-scale performance has not been benchmarked.
- Authentication and role-based authorization are not implemented.

## 9. Security Considerations

Exported audit bundles may contain sensitive information.

Consumers should:

- Store exported bundles securely.
- Restrict access to exported files.
- Avoid sharing bundles through unsecured channels.
- Verify bundles before relying on their integrity evidence.
- Apply appropriate retention and access policies to exported data.

## 10. Summary

Bulk export provides filtered audit event extraction with chain integrity evidence and a verification endpoint.

It supports integrity checking of exported data but does not provide external digital signatures, issuer authenticity, or regulatory certification.

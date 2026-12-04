# Audit Log Retention Policy

## 1. Purpose

The retention policy identifies audit events that are older
than the configured retention period and marks them as archived.

Archived events are not physically deleted.

## 2. Configuration

The retention period is configured through the environment variable:

RETENTION_DAYS=180

The default retention period is 180 days.

## 3. Archive Behavior

The retention service:

1. Calculates the retention cutoff timestamp.
2. Identifies events older than the cutoff.
3. Skips events that are already archived.
4. Creates lifecycle metadata with ARCHIVED status.
5. Commits the archive operation in a database transaction.

## 4. Data Integrity

The original audit event records are not modified.

The following fields remain unchanged:

- Event payload
- Event timestamp
- Content hash
- Previous hash
- Record hash
- Sequence number

Lifecycle metadata is maintained separately from audit event content.

## 5. Hash Chain Verification

Archived events remain in the audit_events table.

The existing verification process continues to verify all events,
including archived events.

Archiving does not change the hash chain.

## 6. API

POST /api/v1/audit/retention/archive

The API archives events older than the configured retention period.

## 7. Limitations

- This implementation marks records as archived in the same database.
- It does not move records to external cold storage.
- It does not physically delete records.
- Access control for retention operations is not implemented
  in this prototype.
# Audit Log Service

A tamper-evident audit logging service built using **Python, FastAPI, SQLAlchemy, and PostgreSQL**.

The application records audit events in a sequential SHA-256 hash chain, supports integrity verification, retention lifecycle tracking, structured redaction, verifiable bulk exports, and compliance access reporting.

## 1. Key Features

- **Audit Event Management:** Create and retrieve audit events with filtering and pagination.
- **Tamper-Evident Hash Chain:** Each event is linked to the previous event using SHA-256 hashes.
- **Chain Verification:** Detect sequence gaps, previous hash mismatches, content modifications, record hash mismatches, and chain-state inconsistencies.
- **Retention Management:** Mark expired events as archived using lifecycle metadata.
- **Structured Redaction:** Mask selected JSON payload fields using JSON Pointer paths without modifying the original stored payload.
- **Bulk Export:** Export events filtered by actor or resource, along with chain integrity evidence.
- **Export Verification:** Validate exported bundles independently using the included chain proof.
- **Compliance Reporting:** Generate account access reports with actor, resource, event type, outcome, date, and pagination filters.
- **Health Checks:** Check application and database availability.

## 2. Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.12 |
| API Framework | FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy 2.x |
| Database Migrations | Alembic |
| Data Validation | Pydantic v2 |
| Database Driver | Psycopg |
| Hashing | SHA-256 |
| Testing | Pytest |
| API Testing | FastAPI TestClient |

## 3. Architecture

```text
Client
  |
  v
FastAPI Application
  |
  +-- Audit API
  |     |
  |     +-- Audit Service
  |     +-- Hash Service
  |     +-- Retention Service
  |     +-- Redaction Service
  |     +-- Export Service
  |
  +-- Compliance API
  |     |
  |     +-- Compliance Service
  |
  +-- Health API
        |
        v
     SQLAlchemy
        |
        v
    PostgreSQL
        |
        +-- audit_events
        +-- chain_state
        +-- audit_event_lifecycle
        +-- audit_redaction_records
```

## 4. How the Audit Hash Chain Works

The application maintains a sequential hash chain.

Each audit event contains:

- `sequence_number`
- `content_hash`
- `previous_hash`
- `record_hash`

The initial previous hash is a 64-character zero value (genesis hash).

When a new event is created:

1. The application locks the chain-state record using a database transaction.
2. It assigns the next sequence number.
3. It calculates the event content hash using canonical JSON and SHA-256.
4. It calculates the record hash using the sequence number, previous hash, and content hash.
5. It inserts the event and updates the chain state in the same transaction.

The chain verification operation recalculates hashes and checks the entire chain.

This helps detect unauthorized changes to stored audit events.

## 5. Project Setup

### Prerequisites

- Python 3.12+
- PostgreSQL
- Git

### Clone the Repository

```bash
git clone https://github.com/ManikantaPakam/audit-log-service.git

cd Audit_Log_Service
```

Use the actual directory created by Git if its name differs.

### Create Virtual Environment

```bash
python3 -m venv venv

source venv/bin/activate
```

### Install Dependencies

```bash
pip install -r requirements.txt
```

## 6. Environment Configuration

Create a `.env` file in the project root.

Configure the following variables:

| Variable | Description |
|---|---|
| APP_NAME | Application name |
| APP_VERSION | Application version |
| DEBUG | Debug mode; false by default |
| DATABASE_URL | PostgreSQL connection URL |
| RETENTION_DAYS | Number of days before events become eligible for archival |
| TEST_DATABASE_URL | Separate PostgreSQL database used by tests |

Example configuration:

```env
APP_NAME=Audit Log Service
APP_VERSION=1.0.0
DEBUG=false

DATABASE_URL=postgresql+psycopg://username:password@localhost:5432/audit_log_service_db

RETENTION_DAYS=180

TEST_DATABASE_URL=postgresql+psycopg://username:password@localhost:5432/audit_log_service_test_db
```

Replace the example database credentials with your local PostgreSQL credentials.

**Important:**
- Never commit `.env` to Git.
- Use a separate test database.
- The test database name must end with `_test_db` because the test fixture validates this naming convention.
- Do not point `TEST_DATABASE_URL` to the main application database.

## 7. Database Migrations

Apply database migrations:

```bash
alembic upgrade head
```

Check the current migration:

```bash
alembic current
```

Display migration history:

```bash
alembic history
```

## 8. Run the Application

Start the FastAPI development server:

```bash
uvicorn app.main:app --reload
```

Application:

```text
http://127.0.0.1:8000
```

Swagger API documentation:

```text
http://127.0.0.1:8000/docs
```

Alternative API documentation:

```text
http://127.0.0.1:8000/redoc
```

## 9. API Endpoints

All versioned endpoints use the `/api/v1` prefix.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Application information |
| GET | `/api/v1/health` | Application health check |
| GET | `/api/v1/health/db` | Database connectivity check |
| POST | `/api/v1/audit/events` | Create an audit event |
| GET | `/api/v1/audit/events` | Retrieve audit events |
| GET | `/api/v1/audit/verify` | Verify the complete audit hash chain |
| POST | `/api/v1/audit/retention/archive` | Mark expired events as archived |
| POST | `/api/v1/audit/events/{sequence_number}/redactions` | Create a redaction record |
| GET | `/api/v1/audit/export` | Export events by actor or resource |
| POST | `/api/v1/audit/export/verify` | Verify an exported bundle |
| GET | `/api/v1/compliance/reports/access` | Generate account access reports |

## 10. Sample API Requests

### Create an Audit Event

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/audit/events" \
-H "Content-Type: application/json" \
-d '{
  "eventType": "ACCOUNT_VIEWED",
  "actorId": "user_101",
  "resourceType": "account",
  "resourceId": "ACC-1001",
  "payload": {
    "action": "view",
    "status": "success"
  }
}'
```

The API returns the created event with its sequence number and hash information.

### Retrieve Audit Events

```bash
curl "http://127.0.0.1:8000/api/v1/audit/events?actorId=user_101"
```

### Verify the Audit Chain

```bash
curl "http://127.0.0.1:8000/api/v1/audit/verify"
```

### Generate a Compliance Access Report

```bash
curl "http://127.0.0.1:8000/api/v1/compliance/reports/access?actorId=user_101"
```

### Export Events by Actor

```bash
curl "http://127.0.0.1:8000/api/v1/audit/export?actorId=user_101"
```

For exact request and response schemas, refer to the Swagger documentation at `/docs`.

## 11. Retention Management

The retention feature identifies events older than the configured retention period.

Default:

```env
RETENTION_DAYS=180
```

The archive operation creates lifecycle metadata with the `ARCHIVED` status.

Important behavior:

- Audit events are not physically deleted.
- Events are not moved to external cold storage.
- Archived events remain part of the original hash chain.
- Repeated archival operations are idempotent.

## 12. Structured Redaction

The redaction feature supports JSON Pointer paths to identify sensitive fields.

Examples:

```text
/reason
/status
/customer/email
/items/0/price
```

Redaction behavior:

- Supports nested JSON objects and arrays.
- Supports multiple redaction paths.
- Masks fields in API responses.
- Preserves the original stored payload.
- Chain verification uses the original stored event data.

**Important:** This implementation provides logical/API-level masking. It does not physically or cryptographically erase the original data from PostgreSQL.

## 13. Bulk Export and Verification

The export functionality supports filtering by:

- Actor ID
- Resource ID

An export bundle contains:

- Bundle version and export timestamp.
- Export filter and selected events.
- Chain proof containing sequence numbers and hashes.
- Chain state information.
- Verification scope.

The verification endpoint checks the chain proof and validates the selected events against it.

The proof provides integrity evidence, but it does not establish issuer authenticity through an external digital signature or trusted checkpoint.

## 14. Compliance Access Reporting

The compliance reporting endpoint provides account access activity information.

Supported filters:

- Date range
- Actor ID
- Resource ID
- Event type
- Outcome status
- Limit and offset

The report classifies access outcomes as:

- `SUCCESS`
- `DENIED`
- `UNKNOWN`

The report does not expose raw event payloads.

The current event classification is based on configured resource-type and event-type patterns. It should not be treated as a formal regulatory classification.

## 15. Running Tests

Ensure the test database is configured in `.env`.

Run all tests:

```bash
pytest -v
```

Run unit tests:

```bash
pytest tests/unit -v
```

Run integration tests:

```bash
pytest tests/integration -v
```

The test fixture validates the test database name before running and resets test data between tests.

## 16. Security and Implementation Limitations

This project demonstrates audit integrity and supporting compliance workflows. The following limitations should be considered before production deployment:

- Authentication and role-based authorization are not implemented.
- Retention is lifecycle tracking, not external archival or physical deletion.
- Redaction masks API responses but preserves original database values.
- Redaction metadata is not independently protected by the primary audit hash chain.
- Export bundles do not include an external digital signature or trusted issuer checkpoint.
- Compliance classifications are application-specific and are not legal or regulatory certifications.
- Large-scale performance and load testing have not been established.
- Production deployment requires additional access controls, secret management, monitoring, backups, and operational hardening.

## 17. Project Structure

```text
Audit_Log_Service/
|
+-- app/
|   +-- api/
|   |   +-- v1/
|   |       +-- audit.py
|   |       +-- compliance.py
|   |       +-- health.py
|   |
|   +-- core/
|   +-- models/
|   +-- schemas/
|   +-- services/
|   +-- main.py
|
+-- migrations/
|   +-- versions/
|
+-- tests/
|   +-- unit/
|   +-- integration/
|
+-- docs/
|   +-- ASSUMPTIONS.md
|   +-- BULK_EXPORT_POLICY.md
|   +-- COMPLIANCE_REPORTING.md
|   +-- AI_TRACEABILITY.md
|   +-- QUALITY_AND_SECURITY.md
|   +-- REDACTION_POLICY.md
|   +-- RETENTION_POLICY.md
|   +-- RISK_REGISTER.md
|   +-- TASK_PLAN.md
|
+-- .env.example
+-- .gitignore
+-- alembic.ini
+-- pytest.ini
+-- requirements.txt
+-- README.md
```

## 18. Documentation

Additional project documentation:

- `docs/ASSUMPTIONS.md` — Project assumptions and design decisions.
- `docs/BULK_EXPORT_POLICY.md` — Export bundle structure and verification behavior.
- `docs/COMPLIANCE_REPORTING.md` — Compliance reporting rules and limitations.
- `docs/AI_TRACEABILITY.md` — AI usage and development traceability.
- `docs/QUALITY_AND_SECURITY.md` — Testing, security controls, and known limitations.
- `docs/REDACTION_POLICY.md` — Structured redaction behavior.
- `docs/RETENTION_POLICY.md` — Retention and archival behavior.
- `docs/RISK_REGISTER.md` — Project risks and mitigations.
- `docs/TASK_PLAN.md` — Implementation task status.

## 19. License

This project was developed as an audit logging and compliance engineering demonstration.
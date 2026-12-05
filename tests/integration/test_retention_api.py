from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy import select
from app.models.audit_event import AuditEvent
from app.models.audit_event_lifecycle import AuditEventLifecycle
from app.services.retention_service import archive_expired_events


def test_archive_expired_events(
    client,
    db_session,
):
    # Step 1: Create an audit event through the API.
    response = client.post(
        "/api/v1/audit/events",
        json={
            "eventType": "ACCOUNT_VIEWED",
            "actorId": "user_101",
            "resourceType": "account",
            "resourceId": "ACC-1001",
            "payload": {
                "action": "view",
                "status": "success",
            },
        },
    )

    assert response.status_code == 201

    created_event = response.json()
    sequence_number = created_event["sequenceNumber"]

    # Step 2: Use a future reference time to make the event expired.
    # This is an internal service test input, not an API parameter.
    future_time = (
        datetime.now(timezone.utc)
        + timedelta(days=365)
    )

    result = archive_expired_events(
        db=db_session,
        as_of=future_time,
    )

    # Step 3: Check archive result.
    assert result["archived_count"] == 1
    assert sequence_number in result["archived_sequence_numbers"]

    # Step 4: Check lifecycle metadata.
    lifecycle = db_session.get(
        AuditEventLifecycle,
        sequence_number,
    )

    assert lifecycle is not None
    assert lifecycle.status == "ARCHIVED"

    # Step 5: Verify original event still exists.
    event = db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.sequence_number == sequence_number
        )
    )

    assert event is not None
    assert event.event_type == "ACCOUNT_VIEWED"


def test_archive_operation_is_idempotent(
    client,
    db_session,
):
    # Create an audit event.
    response = client.post(
        "/api/v1/audit/events",
        json={
            "eventType": "ACCOUNT_VIEWED",
            "actorId": "user_102",
            "resourceType": "account",
            "resourceId": "ACC-1002",
            "payload": {
                "action": "view",
                "status": "success",
            },
        },
    )

    assert response.status_code == 201

    future_time = (
        datetime.now(timezone.utc)
        + timedelta(days=365)
    )

    # First archive operation.
    first_result = archive_expired_events(
        db=db_session,
        as_of=future_time,
    )

    assert first_result["archived_count"] == 1

    # Second archive operation should not archive it again.
    second_result = archive_expired_events(
        db=db_session,
        as_of=future_time,
    )

    assert second_result["archived_count"] == 0


def test_retention_api_returns_success(client):
    response = client.post(
        "/api/v1/audit/retention/archive",
    )

    assert response.status_code == 200

    body = response.json()

    assert "retentionDays" in body
    assert "cutoffTimestamp" in body
    assert "archivedCount" in body
    assert "archivedSequenceNumbers" in body
    assert "message" in body


def test_hash_chain_remains_valid_after_archiving(
    client,
    db_session,
):
    # Create an audit event.
    response = client.post(
        "/api/v1/audit/events",
        json={
            "eventType": "ACCOUNT_VIEWED",
            "actorId": "user_103",
            "resourceType": "account",
            "resourceId": "ACC-1003",
            "payload": {
                "action": "view",
                "status": "success",
            },
        },
    )

    assert response.status_code == 201

    future_time = (
        datetime.now(timezone.utc)
        + timedelta(days=365)
    )

    # Archive the event.
    archive_expired_events(
        db=db_session,
        as_of=future_time,
    )

    # Verify the complete hash chain.
    verification_response = client.get(
        "/api/v1/audit/verify"
    )

    assert verification_response.status_code == 200
    assert verification_response.json()["isValid"] is True


def test_retention_rejects_naive_reference_timestamp(db_session):

    naive_timestamp = datetime(2026, 12, 5, 10, 0, 0)

    with pytest.raises(ValueError, match="timezone"):
        archive_expired_events(
            db=db_session,
            as_of=naive_timestamp,
        )
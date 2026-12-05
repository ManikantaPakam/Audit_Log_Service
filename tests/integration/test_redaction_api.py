from sqlalchemy import select

from app.models.audit_event import AuditEvent


def create_test_event(client, payload=None):

    event_data = {
        "eventType": "ACCOUNT_ACCESS_DENIED",
        "actorId": "user_101",
        "resourceType": "account",
        "resourceId": "ACC-1001",
        "payload": payload or {
            "action": "view",
            "reason": "Insufficient permissions",
            "status": "denied",
        },
    }

    response = client.post(
        "/api/v1/audit/events",
        json=event_data,
    )

    assert response.status_code == 201

    return response.json()


def test_redaction_masks_payload_and_preserves_original(
    client,
    db_session,
):

    # Step 1: Create an audit event.
    event_response = create_test_event(client)

    sequence_number = event_response["sequenceNumber"]

    # Step 2: Read original event from database.
    event = db_session.execute(
        select(AuditEvent).where(
            AuditEvent.sequence_number == sequence_number
        )
    ).scalar_one()

    original_payload = event.payload.copy()
    original_content_hash = event.content_hash
    original_record_hash = event.record_hash

    # Step 3: Create redaction.
    redaction_response = client.post(
        f"/api/v1/audit/events/{sequence_number}/redactions",
        json={
            "redactedFields": [
                "/reason",
                "/status",
            ],
            "reason": "Sensitive information",
            "redactedBy": "admin_101",
        },
    )

    assert redaction_response.status_code == 201

    # Step 4: Verify API returns masked payload.
    list_response = client.get(
        "/api/v1/audit/events",
        params={"limit": 10},
    )

    assert list_response.status_code == 200

    events = list_response.json()["events"]

    redacted_event = next(
        item
        for item in events
        if item["sequenceNumber"] == sequence_number
    )

    assert redacted_event["payload"]["reason"] == "[REDACTED]"
    assert redacted_event["payload"]["status"] == "[REDACTED]"

    # Step 5: Verify original database payload is unchanged.
    db_session.expire_all()

    stored_event = db_session.execute(
        select(AuditEvent).where(
            AuditEvent.sequence_number == sequence_number
        )
    ).scalar_one()

    assert stored_event.payload == original_payload
    assert stored_event.content_hash == original_content_hash
    assert stored_event.record_hash == original_record_hash


def test_hash_chain_remains_valid_after_redaction(client):

    # Create an event.
    event_response = create_test_event(client)

    sequence_number = event_response["sequenceNumber"]

    # Redact one field.
    redaction_response = client.post(
        f"/api/v1/audit/events/{sequence_number}/redactions",
        json={
            "redactedFields": ["/reason"],
            "reason": "Sensitive information",
            "redactedBy": "admin_101",
        },
    )

    assert redaction_response.status_code == 201

    # Verify the complete hash chain.
    verification_response = client.get(
        "/api/v1/audit/verify"
    )

    assert verification_response.status_code == 200

    verification_data = verification_response.json()

    assert verification_data["isValid"] is True


def test_redaction_rejects_non_existing_field(client):

    event_response = create_test_event(client)

    sequence_number = event_response["sequenceNumber"]

    response = client.post(
        f"/api/v1/audit/events/{sequence_number}/redactions",
        json={
            "redactedFields": ["/email"],
            "reason": "Sensitive information",
            "redactedBy": "admin_101",
        },
    )

    assert response.status_code == 400


def test_redaction_returns_404_for_missing_event(client):

    response = client.post(
        "/api/v1/audit/events/999999/redactions",
        json={
            "redactedFields": ["/reason"],
            "reason": "Sensitive information",
            "redactedBy": "admin_101",
        },
    )

    assert response.status_code == 404


def test_nested_and_array_redaction(client):

    event_response = create_test_event(
        client,
        payload={
            "account": {
                "number": "ACC-1001",
            },
            "items": [
                {
                    "value": "Sensitive value",
                }
            ],
        },
    )

    sequence_number = event_response["sequenceNumber"]

    response = client.post(
        f"/api/v1/audit/events/{sequence_number}/redactions",
        json={
            "redactedFields": [
                "/account/number",
                "/items/0/value",
            ],
            "reason": "Sensitive information",
            "redactedBy": "admin_101",
        },
    )

    assert response.status_code == 201

    list_response = client.get(
        "/api/v1/audit/events",
        params={"limit": 10},
    )

    assert list_response.status_code == 200

    events = list_response.json()["events"]

    redacted_event = next(
        item
        for item in events
        if item["sequenceNumber"] == sequence_number
    )

    assert (
        redacted_event["payload"]["account"]["number"]
        == "[REDACTED]"
    )

    assert (
        redacted_event["payload"]["items"][0]["value"]
        == "[REDACTED]"
    )
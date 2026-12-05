from sqlalchemy import select

from app.models.audit_event import AuditEvent


BASE_URL = "/api/v1/audit"


def create_event_payload(
    event_type="ACCOUNT_ACCESS",
    actor_id="user_101",
    resource_type="account",
    resource_id="ACC-1001",
):
    return {
        "eventType": event_type,
        "actorId": actor_id,
        "resourceType": resource_type,
        "resourceId": resource_id,
        "payload": {
            "action": "view",
            "status": "success",
        },
    }


def create_event(client, **kwargs):

    return client.post(
        f"{BASE_URL}/events",
        json=create_event_payload(**kwargs),
    )


def test_create_audit_event(client):

    response = create_event(client)

    assert response.status_code == 201

    data = response.json()

    assert data["id"] is not None
    assert data["sequenceNumber"] == 1
    assert data["eventType"] == "ACCOUNT_ACCESS"
    assert data["actorId"] == "user_101"

    assert len(data["contentHash"]) == 64
    assert len(data["previousHash"]) == 64
    assert len(data["recordHash"]) == 64


def test_create_multiple_events_generate_sequential_numbers(client):

    first = create_event(client)

    second = create_event(
        client,
        actor_id="user_102",
        resource_id="ACC-1002",
    )

    assert first.status_code == 201
    assert second.status_code == 201

    first_data = first.json()
    second_data = second.json()

    assert first_data["sequenceNumber"] == 1
    assert second_data["sequenceNumber"] == 2

    assert second_data["previousHash"] == first_data["recordHash"]


def test_get_all_audit_events(client):

    create_event(client)
    create_event(client, actor_id="user_102")

    response = client.get(f"{BASE_URL}/events")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2
    assert len(data["events"]) == 2


def test_filter_events_by_actor_id(client):

    create_event(client, actor_id="user_101")
    create_event(client, actor_id="user_102")
    create_event(client, actor_id="user_101")

    response = client.get(
        f"{BASE_URL}/events",
        params={"actorId": "user_101"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2

    assert all(
        event["actorId"] == "user_101"
        for event in data["events"]
    )


def test_filter_events_by_resource(client):

    create_event(
        client,
        resource_type="account",
        resource_id="ACC-1001",
    )

    create_event(
        client,
        resource_type="account",
        resource_id="ACC-1002",
    )

    create_event(
        client,
        resource_type="document",
        resource_id="DOC-1001",
    )

    response = client.get(
        f"{BASE_URL}/events",
        params={
            "resourceType": "account",
            "resourceId": "ACC-1001",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["events"][0]["resourceId"] == "ACC-1001"


def test_filter_events_by_event_type(client):

    create_event(client, event_type="ACCOUNT_ACCESS")
    create_event(client, event_type="ACCOUNT_ACCESS_DENIED")
    create_event(client, event_type="ACCOUNT_ACCESS")

    response = client.get(
        f"{BASE_URL}/events",
        params={"eventType": "ACCOUNT_ACCESS"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2


def test_pagination(client):

    for index in range(5):
        create_event(client, actor_id=f"user_{index}")

    response = client.get(
        f"{BASE_URL}/events",
        params={
            "limit": 2,
            "offset": 1,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 5
    assert data["limit"] == 2
    assert data["offset"] == 1
    assert len(data["events"]) == 2

    assert data["events"][0]["sequenceNumber"] == 2
    assert data["events"][1]["sequenceNumber"] == 3


def test_filter_events_by_timestamp_range(client):

    created = create_event(client)

    assert created.status_code == 201

    event_timestamp = created.json()["eventTimestamp"]

    response = client.get(
        f"{BASE_URL}/events",
        params={
            "from": event_timestamp,
            "to": event_timestamp,
        },
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_invalid_timestamp_range_returns_400(client):

    response = client.get(
        f"{BASE_URL}/events",
        params={
            "from": "2026-12-05T12:00:00+00:00",
            "to": "2026-12-04T12:00:00+00:00",
        },
    )

    assert response.status_code == 400


def test_verify_valid_hash_chain(client):

    create_event(client)
    create_event(client, actor_id="user_102")
    create_event(client, actor_id="user_103")

    response = client.get(f"{BASE_URL}/verify")

    assert response.status_code == 200

    data = response.json()

    assert data["isValid"] is True
    assert data["totalRecords"] == 3
    assert data["verifiedRecords"] == 3
    assert data["firstInvalidSequence"] is None
    assert data["violationType"] is None


def test_verify_detects_payload_tampering(client, db_session):

    create_event(client)
    create_event(client, actor_id="user_102")
    create_event(client, actor_id="user_103")

    event = db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.sequence_number == 2
        )
    )

    event.payload = {
        "action": "tampered",
        "status": "modified",
    }

    db_session.commit()

    response = client.get(f"{BASE_URL}/verify")

    assert response.status_code == 200

    data = response.json()

    assert data["isValid"] is False
    assert data["totalRecords"] == 3
    assert data["verifiedRecords"] == 1
    assert data["firstInvalidSequence"] == 2
    assert data["violationType"] == "content_hash_mismatch"


def test_invalid_event_payload_returns_422(client):

    response = client.post(
        f"{BASE_URL}/events",
        json={
            "eventType": "",
            "actorId": "user_101",
            "resourceType": "account",
            "resourceId": "ACC-1001",
            "payload": {
                "action": "view",
            },
        },
    )

    assert response.status_code == 422


def test_audit_api_rejects_naive_timestamp(client):

    response = client.get(
        f"{BASE_URL}/events",
        params={
            "from": "2026-12-05T10:00:00",
        },
    )

    assert response.status_code == 400
    assert "timezone" in response.json()["detail"].lower()


def test_audit_api_rejects_invalid_pagination(client):

    response = client.get(
        f"{BASE_URL}/events",
        params={"limit": 0},
    )

    assert response.status_code == 422
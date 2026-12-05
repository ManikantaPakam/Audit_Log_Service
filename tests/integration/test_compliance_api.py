from datetime import datetime, timedelta, timezone


def create_test_event(
    client,
    event_type="ACCOUNT_ACCESSED",
    actor_id="user_101",
    resource_type="account",
    resource_id="ACC-1001",
    payload=None,
):
    event_data = {
        "eventType": event_type,
        "actorId": actor_id,
        "resourceType": resource_type,
        "resourceId": resource_id,
        "payload": payload or {
            "action": "view",
            "status": "success",
        },
    }

    response = client.post(
        "/api/v1/audit/events",
        json=event_data,
    )

    assert response.status_code == 201

    return response.json()


def test_compliance_report_returns_account_access_events(client):

    create_test_event(
        client,
        event_type="ACCOUNT_ACCESSED",
        payload={"action": "view", "status": "success"},
    )

    create_test_event(
        client,
        event_type="ACCOUNT_ACCESS_DENIED",
        payload={"action": "view", "status": "denied"},
    )

    # This event should not appear in account access report.
    create_test_event(
        client,
        event_type="ORDER_CREATED",
        resource_type="order",
        resource_id="ORD-1001",
    )

    response = client.get(
        "/api/v1/compliance/reports/access"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["summary"]["totalAttempts"] == 2
    assert data["summary"]["successfulAttempts"] == 1
    assert data["summary"]["deniedAttempts"] == 1
    assert len(data["records"]) == 2


def test_compliance_report_classifies_denied_attempts(client):

    create_test_event(
        client,
        event_type="ACCOUNT_ACCESS_DENIED",
        payload={
            "action": "view",
            "status": "denied",
        },
    )

    response = client.get(
        "/api/v1/compliance/reports/access",
        params={"status": "DENIED"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["summary"]["totalAttempts"] == 1
    assert data["summary"]["deniedAttempts"] == 1

    assert data["records"][0]["outcome"] == "DENIED"


def test_compliance_report_classifies_successful_attempts(client):

    create_test_event(
        client,
        event_type="ACCOUNT_ACCESSED",
        payload={
            "action": "view",
            "status": "success",
        },
    )

    response = client.get(
        "/api/v1/compliance/reports/access",
        params={"status": "SUCCESS"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["summary"]["totalAttempts"] == 1
    assert data["summary"]["successfulAttempts"] == 1

    assert data["records"][0]["outcome"] == "SUCCESS"


def test_compliance_report_filters_by_actor_id(client):

    create_test_event(
        client,
        actor_id="user_101",
    )

    create_test_event(
        client,
        actor_id="user_202",
    )

    response = client.get(
        "/api/v1/compliance/reports/access",
        params={"actorId": "user_101"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["summary"]["totalAttempts"] == 1
    assert data["records"][0]["actorId"] == "user_101"


def test_compliance_report_filters_by_resource_id(client):

    create_test_event(
        client,
        resource_id="ACC-1001",
    )

    create_test_event(
        client,
        resource_id="ACC-2002",
    )

    response = client.get(
        "/api/v1/compliance/reports/access",
        params={"resourceId": "ACC-1001"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["summary"]["totalAttempts"] == 1
    assert data["records"][0]["resourceId"] == "ACC-1001"


def test_compliance_report_supports_date_range(client):

    event = create_test_event(client)

    event_timestamp = datetime.fromisoformat(
        event["eventTimestamp"]
    )

    from_timestamp = event_timestamp - timedelta(minutes=1)
    to_timestamp = event_timestamp + timedelta(minutes=1)

    response = client.get(
        "/api/v1/compliance/reports/access",
        params={
            "from": from_timestamp.isoformat(),
            "to": to_timestamp.isoformat(),
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["summary"]["totalAttempts"] == 1


def test_compliance_report_supports_pagination(client):

    for index in range(3):
        create_test_event(
            client,
            actor_id=f"user_{index}",
            resource_id=f"ACC-{index}",
        )

    response = client.get(
        "/api/v1/compliance/reports/access",
        params={
            "limit": 2,
            "offset": 0,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["summary"]["totalAttempts"] == 3
    assert len(data["records"]) == 2
    assert data["limit"] == 2
    assert data["offset"] == 0


def test_compliance_report_rejects_invalid_status(client):

    response = client.get(
        "/api/v1/compliance/reports/access",
        params={"status": "INVALID"},
    )

    assert response.status_code == 400


def test_compliance_report_rejects_invalid_date_range(client):

    now = datetime.now(timezone.utc)

    from_timestamp = now + timedelta(days=1)
    to_timestamp = now

    response = client.get(
        "/api/v1/compliance/reports/access",
        params={
            "from": from_timestamp.isoformat(),
            "to": to_timestamp.isoformat(),
        },
    )

    assert response.status_code == 400


def test_compliance_api_rejects_naive_timestamp(client):

    response = client.get(
        "/api/v1/compliance/reports/access",
        params={
            "from": "2026-12-05T10:00:00",
        },
    )

    assert response.status_code == 400
    assert "timezone" in response.json()["detail"].lower()


def test_compliance_api_rejects_invalid_limit(client):

    response = client.get(
        "/api/v1/compliance/reports/access",
        params={"limit": 0},
    )

    assert response.status_code == 422
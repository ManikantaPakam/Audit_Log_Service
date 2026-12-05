def create_event(
    client,
    actor_id="user_101",
    resource_id="ACC-1001",
    payload=None,
):

    response = client.post(
        "/api/v1/audit/events",
        json={
            "eventType": "ACCOUNT_VIEWED",
            "actorId": actor_id,
            "resourceType": "account",
            "resourceId": resource_id,
            "payload": payload or {
                "action": "view",
                "status": "success",
            },
        },
    )

    assert response.status_code == 201

    return response.json()


def test_export_by_actor_id(client):

    create_event(
        client,
        actor_id="user_101",
        resource_id="ACC-1001",
    )

    create_event(
        client,
        actor_id="user_202",
        resource_id="ACC-1002",
    )

    response = client.get(
        "/api/v1/audit/export",
        params={"actorId": "user_101"},
    )

    assert response.status_code == 200

    bundle = response.json()

    assert bundle["exportFilter"] == {
        "actorId": "user_101"
    }

    assert bundle["totalEvents"] == 1

    assert bundle["events"][0]["actorId"] == "user_101"

    # Chain proof contains all events, not only filtered events.
    assert len(bundle["chainProof"]) == 2


def test_export_by_resource_id(client):

    create_event(
        client,
        actor_id="user_101",
        resource_id="ACC-1001",
    )

    create_event(
        client,
        actor_id="user_202",
        resource_id="ACC-1002",
    )

    response = client.get(
        "/api/v1/audit/export",
        params={"resourceId": "ACC-1001"},
    )

    assert response.status_code == 200

    bundle = response.json()

    assert bundle["exportFilter"] == {
        "resourceId": "ACC-1001"
    }

    assert bundle["totalEvents"] == 1

    assert bundle["events"][0]["resourceId"] == "ACC-1001"


def test_export_bundle_verification(client):

    create_event(
        client,
        actor_id="user_101",
        resource_id="ACC-1001",
    )

    create_event(
        client,
        actor_id="user_101",
        resource_id="ACC-1002",
    )

    export_response = client.get(
        "/api/v1/audit/export",
        params={"actorId": "user_101"},
    )

    assert export_response.status_code == 200

    bundle = export_response.json()

    verification_response = client.post(
        "/api/v1/audit/export/verify",
        json={
            "bundle": bundle,
        },
    )

    assert verification_response.status_code == 200

    result = verification_response.json()

    assert result["isValid"] is True
    assert result["verifiedProofRecords"] == 2
    assert result["verifiedEventContents"] == 2


def test_export_verification_detects_tampered_payload(client):

    create_event(
        client,
        actor_id="user_101",
        resource_id="ACC-1001",
    )

    export_response = client.get(
        "/api/v1/audit/export",
        params={"actorId": "user_101"},
    )

    assert export_response.status_code == 200

    bundle = export_response.json()

    # Tamper with exported event payload.
    bundle["events"][0]["payload"]["status"] = "tampered"

    verification_response = client.post(
        "/api/v1/audit/export/verify",
        json={
            "bundle": bundle,
        },
    )

    assert verification_response.status_code == 200

    result = verification_response.json()

    assert result["isValid"] is False
    assert result["violationType"] == "content_hash_mismatch"


def test_export_requires_exactly_one_filter(client):

    response = client.get(
        "/api/v1/audit/export"
    )

    assert response.status_code == 400

    response = client.get(
        "/api/v1/audit/export",
        params={
            "actorId": "user_101",
            "resourceId": "ACC-1001",
        },
    )

    assert response.status_code == 400


def test_export_includes_redaction_metadata(client):

    event = create_event(
        client,
        actor_id="user_101",
        resource_id="ACC-1001",
        payload={
            "action": "view",
            "reason": "Sensitive information",
        },
    )

    sequence_number = event["sequenceNumber"]

    redaction_response = client.post(
        f"/api/v1/audit/events/{sequence_number}/redactions",
        json={
            "redactedFields": ["/reason"],
            "reason": "Sensitive information",
            "redactedBy": "admin_101",
        },
    )

    assert redaction_response.status_code == 201

    export_response = client.get(
        "/api/v1/audit/export",
        params={"actorId": "user_101"},
    )

    assert export_response.status_code == 200

    bundle = export_response.json()

    exported_event = bundle["events"][0]

    assert exported_event["payload"]["reason"] == "[REDACTED]"

    assert len(exported_event["redactions"]) == 1

    assert (
        exported_event["redactions"][0]["redactedBy"]
        == "admin_101"
    )

    verification_response = client.post(
        "/api/v1/audit/export/verify",
        json={"bundle": bundle},
    )

    assert verification_response.status_code == 200

    result = verification_response.json()

    assert result["isValid"] is True
    assert result["skippedRedactedEventContents"] == 1
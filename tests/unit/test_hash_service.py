from datetime import datetime, timezone
from uuid import uuid4

from app.services.hash_service import (
    generate_content_hash,
    generate_record_hash,
    generate_sha256,
)


def test_same_data_produces_same_hash():

    data = {
        "actor_id": "employee_101",
        "event_type": "ACCOUNT_ACCESSED",
    }

    first_hash = generate_sha256(data)
    second_hash = generate_sha256(data)

    assert first_hash == second_hash


def test_different_data_produces_different_hash():

    first_hash = generate_sha256({
        "actor_id": "employee_101",
    })

    second_hash = generate_sha256({
        "actor_id": "employee_102",
    })

    assert first_hash != second_hash


def test_record_hash_depends_on_previous_hash():

    first_hash = generate_record_hash(
        sequence_number=2,
        previous_hash="a" * 64,
        content_hash="b" * 64,
    )

    second_hash = generate_record_hash(
        sequence_number=2,
        previous_hash="c" * 64,
        content_hash="b" * 64,
    )

    assert first_hash != second_hash


def test_content_hash_generation():

    result = generate_content_hash(
        event_id=uuid4(),
        event_type="ACCOUNT_ACCESSED",
        actor_id="employee_101",
        resource_type="customer_account",
        resource_id="ACC-1001",
        payload={"action": "read"},
        event_timestamp=datetime.now(timezone.utc),
    )

    assert len(result) == 64
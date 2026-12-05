import json
import math
import pytest
from datetime import datetime, timezone, timedelta, tzinfo
from uuid import uuid4
from app.services.hash_service import (
    canonical_json,
    normalize_timestamp,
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


def test_dictionary_key_order_does_not_change_hash():

    first_data = {
        "actor_id": "employee_101",
        "event_type": "ACCOUNT_ACCESSED",
        "resource_id": "ACC-1001",
    }

    second_data = {
        "resource_id": "ACC-1001",
        "event_type": "ACCOUNT_ACCESSED",
        "actor_id": "employee_101",
    }

    assert generate_sha256(first_data) == generate_sha256(second_data)


def test_nested_dictionary_key_order_does_not_change_hash():

    first_data = {
        "payload": {
            "user": {
                "name": "Ravi",
                "role": "admin",
            }
        }
    }

    second_data = {
        "payload": {
            "user": {
                "role": "admin",
                "name": "Ravi",
            }
        }
    }

    assert generate_sha256(first_data) == generate_sha256(second_data)


def test_unicode_data_produces_valid_hash():

    data = {
        "actor": "మణికంఠ",
        "action": "ఖాతా వీక్షణ",
    }

    result = generate_sha256(data)

    assert len(result) == 64
    assert all(character in "0123456789abcdef" for character in result)


def test_canonical_json_preserves_unicode():

    result = canonical_json({
        "message": "నమస్కారం",
    })

    assert "నమస్కారం" in result
    assert "\\u" not in result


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


def test_record_hash_depends_on_sequence_number():

    first_hash = generate_record_hash(
        sequence_number=1,
        previous_hash="a" * 64,
        content_hash="b" * 64,
    )

    second_hash = generate_record_hash(
        sequence_number=2,
        previous_hash="a" * 64,
        content_hash="b" * 64,
    )

    assert first_hash != second_hash


def test_record_hash_depends_on_content_hash():

    first_hash = generate_record_hash(
        sequence_number=1,
        previous_hash="a" * 64,
        content_hash="b" * 64,
    )

    second_hash = generate_record_hash(
        sequence_number=1,
        previous_hash="a" * 64,
        content_hash="c" * 64,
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


def test_same_instant_with_different_timezone_has_same_hash():

    utc_timestamp = datetime(
        2026, 12, 5, 10, 0, 0,
        tzinfo=timezone.utc,
    )

    ist_timestamp = datetime(
        2026, 12, 5, 15, 30, 0,
        tzinfo=timezone(timedelta(hours=5, minutes=30)),
    )

    event_id = uuid4()

    first_hash = generate_content_hash(
        event_id=event_id,
        event_type="ACCOUNT_ACCESSED",
        actor_id="employee_101",
        resource_type="account",
        resource_id="ACC-1001",
        payload={"action": "read"},
        event_timestamp=utc_timestamp,
    )

    second_hash = generate_content_hash(
        event_id=event_id,
        event_type="ACCOUNT_ACCESSED",
        actor_id="employee_101",
        resource_type="account",
        resource_id="ACC-1001",
        payload={"action": "read"},
        event_timestamp=ist_timestamp,
    )

    assert first_hash == second_hash


def test_naive_datetime_is_rejected():

    timestamp = datetime(2026, 12, 5, 10, 0, 0)

    with pytest.raises(ValueError):
        normalize_timestamp(timestamp)


def test_timezone_offset_none_is_rejected():

    class InvalidTimezone(tzinfo):

        def utcoffset(self, dt):
            return None

    timestamp = datetime(
        2026, 12, 5, 10, 0, 0,
        tzinfo=InvalidTimezone(),
    )

    with pytest.raises(ValueError):
        normalize_timestamp(timestamp)


def test_nan_is_rejected():

    with pytest.raises(ValueError):
        generate_sha256({
            "amount": math.nan,
        })


def test_infinity_is_rejected():

    with pytest.raises(ValueError):
        generate_sha256({
            "amount": math.inf,
        })


def test_content_hash_changes_when_payload_changes():

    event_id = uuid4()
    timestamp = datetime.now(timezone.utc)

    first_hash = generate_content_hash(
        event_id=event_id,
        event_type="ACCOUNT_ACCESSED",
        actor_id="employee_101",
        resource_type="account",
        resource_id="ACC-1001",
        payload={"action": "read"},
        event_timestamp=timestamp,
    )

    second_hash = generate_content_hash(
        event_id=event_id,
        event_type="ACCOUNT_ACCESSED",
        actor_id="employee_101",
        resource_type="account",
        resource_id="ACC-1001",
        payload={"action": "write"},
        event_timestamp=timestamp,
    )

    assert first_hash != second_hash


def test_timestamp_normalization_returns_utc():

    timestamp = datetime(
        2026, 12, 5, 15, 30, 0,
        tzinfo=timezone(timedelta(hours=5, minutes=30)),
    )

    result = normalize_timestamp(timestamp)

    assert result == "2026-12-05T10:00:00.000000+00:00"
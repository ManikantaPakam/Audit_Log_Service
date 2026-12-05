import hashlib
import json

from datetime import datetime, timezone
from uuid import UUID


def normalize_timestamp(value: datetime) -> str:
    """
    Normalize a timezone-aware datetime to UTC ISO format.

    Naive datetimes are rejected to avoid inconsistent hash generation.
    """

    if not isinstance(value, datetime):
        raise TypeError("Timestamp must be a datetime object.")

    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(
            "Timestamp must contain valid timezone information."
        )

    utc_value = value.astimezone(timezone.utc)

    return utc_value.isoformat(timespec="microseconds")


def canonical_json(data: dict) -> str:
    """
    Convert data into deterministic JSON.

    - Sort dictionary keys.
    - Remove unnecessary whitespace.
    - Preserve Unicode characters.
    - Reject NaN and Infinity.
    """

    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def generate_sha256(data: dict) -> str:
    """Generate SHA-256 hash from canonical JSON."""

    serialized_data = canonical_json(data)

    return hashlib.sha256(
        serialized_data.encode("utf-8")
    ).hexdigest()


def generate_content_hash(
    event_id: UUID,
    event_type: str,
    actor_id: str,
    resource_type: str,
    resource_id: str,
    payload: dict,
    event_timestamp: datetime,
) -> str:
    """Generate hash representing the complete audit event content."""

    event_content = {
        "id": str(event_id),
        "event_type": event_type,
        "actor_id": actor_id,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "payload": payload,
        "event_timestamp": normalize_timestamp(event_timestamp),
    }

    return generate_sha256(event_content)


def generate_record_hash(
    sequence_number: int,
    previous_hash: str,
    content_hash: str,
) -> str:
    """Generate hash linking an event to the previous chain record."""

    record_data = {
        "sequence_number": sequence_number,
        "previous_hash": previous_hash,
        "content_hash": content_hash,
    }

    return generate_sha256(record_data)
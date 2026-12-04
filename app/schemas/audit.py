from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


def to_camel(string: str) -> str:
    first, *rest = string.split("_")

    return first + "".join(
        word.capitalize() for word in rest
    )


class AuditSchema(BaseModel):

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class AuditEventCreate(AuditSchema):

    event_type: str = Field(
        min_length=1,
        max_length=100,
    )

    actor_id: str = Field(
        min_length=1,
        max_length=100,
    )

    resource_type: str = Field(
        min_length=1,
        max_length=100,
    )

    resource_id: str = Field(
        min_length=1,
        max_length=100,
    )

    payload: dict[str, Any]


class AuditEventResponse(AuditSchema):

    id: UUID

    sequence_number: int

    event_type: str

    actor_id: str

    resource_type: str

    resource_id: str

    payload: dict[str, Any]

    event_timestamp: datetime

    content_hash: str

    previous_hash: str

    record_hash: str


class AuditEventListResponse(AuditSchema):

    total: int

    limit: int

    offset: int

    events: list[AuditEventResponse]


class AuditVerificationResponse(AuditSchema):

    is_valid: bool

    total_records: int

    verified_records: int

    first_invalid_sequence: int | None = None

    violation_type: str | None = None

    message: str
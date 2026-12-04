from datetime import datetime
from uuid import UUID

from pydantic import Field, field_validator

from app.schemas.audit import AuditSchema


class RedactionCreate(AuditSchema):

    redacted_fields: list[str] = Field(
        min_length=1,
        description="JSON Pointer paths of fields to redact",
    )

    reason: str = Field(
        min_length=3,
        max_length=1000,
    )

    redacted_by: str = Field(
        min_length=1,
        max_length=100,
    )

    @field_validator("redacted_fields")
    @classmethod
    def validate_redacted_fields(
        cls,
        fields: list[str],
    ) -> list[str]:

        if not fields:
            raise ValueError(
                "At least one field must be provided for redaction."
            )

        for path in fields:

            if not path.startswith("/") or path == "/":
                raise ValueError(
                    f"Invalid JSON Pointer path: {path}"
                )

            if path.endswith("/"):
                raise ValueError(
                    f"Invalid JSON Pointer path: {path}"
                )

            if "~" in path:
                import re

                if re.search(r"~(?![01])", path):
                    raise ValueError(
                        f"Invalid JSON Pointer escape sequence: {path}"
                    )

        return fields

    @field_validator("reason", "redacted_by")
    @classmethod
    def validate_non_empty_strings(cls, value: str) -> str:

        if not value.strip():
            raise ValueError("This field cannot be empty.")

        return value.strip()


class RedactionResponse(AuditSchema):

    id: UUID

    sequence_number: int

    redacted_fields: list[str]

    reason: str

    redacted_by: str

    created_at: datetime
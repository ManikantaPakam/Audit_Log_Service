from datetime import datetime
from typing import Any

from pydantic import Field

from app.schemas.audit import AuditSchema


class ExportBundleResponse(AuditSchema):

    bundle_version: str

    exported_at: datetime

    export_filter: dict[str, str]

    total_events: int

    events: list[dict[str, Any]]

    chain_proof: list[dict[str, Any]]

    chain_state: dict[str, Any]

    verification_scope: dict[str, Any]


class ExportBundleVerificationRequest(AuditSchema):

    bundle: dict[str, Any] = Field(
        description="Complete exported audit bundle."
    )


class ExportBundleVerificationResponse(AuditSchema):

    is_valid: bool

    total_proof_records: int

    verified_proof_records: int

    verified_event_contents: int

    skipped_redacted_event_contents: int

    first_invalid_sequence: int | None = None

    violation_type: str | None = None

    message: str